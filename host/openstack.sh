#!/usr/bin/env bash
# Run as your normal user on the Debian host after creating cloud01.
set -euo pipefail
cd "$(dirname "$0")/.."
guest=lab@10.77.0.11
image=/var/lib/libvirt/images/cloud-lab/debian-13-generic-amd64.qcow2
if (( EUID == 0 )); then echo "Run without sudo." >&2; exit 1; fi
case "$*" in
  ""|--bundled-collections) ;;
  *) echo "Usage: host/openstack.sh [--bundled-collections]" >&2; exit 2 ;;
esac

# Wait for the guest's first boot before touching apt. Only cloud01 runs Kolla.
scp -o ConnectionAttempts=60 -o ConnectTimeout=5 kolla/globals.d/10-base.yml "$guest:"
# Pass only the locally validated literal option to the guest's Bash.
# shellcheck disable=SC2029
ssh "$guest" 'bash -se --' "$@" <<'GUEST'
cd "$HOME"
# Code 2 means first boot finished with warnings. Continue, because later steps check what they need.
code=0
timeout 600s cloud-init status --wait || code=$?
if [ "$code" -eq 2 ]; then
  echo "cloud-init reported warnings. Continuing. Details: cloud-init status --long" >&2
elif [ "$code" -eq 124 ]; then
  echo "Still waiting for cloud-init. Check 'cloud-init status --long' before retrying." >&2
  exit 1
elif [ "$code" -ne 0 ]; then
  echo "First boot failed. Inspect 'cloud-init status --long' on cloud01." >&2
  exit 1
fi
if ! host=$(hostname -s) || [ "$host" != cloud01 ] || [ ! -c /dev/kvm ]; then
  echo "Expected cloud01 with /dev/kvm. Check nested virtualization on the host." >&2
  exit 1
fi
ip -br addr show mgmt0
ip link show prov0
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y git python3-venv python3-dev libffi-dev gcc libssl-dev libdbus-glib-1-dev </dev/null
python3 -m venv ~/kolla
source ~/kolla/bin/activate
if [ ! -x ~/kolla/bin/kolla-ansible ]; then
  pip install git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
fi
share=~/kolla/share/kolla-ansible
if [ "${1:-}" = --bundled-collections ]; then
  # Keep the lab-tested Galaxy fallback separate from Kolla's ansible-core.
  pip install --no-deps --upgrade --target "$HOME/kolla-collections" ansible==12.3.0
  ansible-galaxy collection install --no-deps --force -r "$share/requirements.yml" -p "$HOME/.ansible/collections"
  export ANSIBLE_COLLECTIONS_PATH="$HOME/kolla-collections:$HOME/.ansible/collections:/usr/share/ansible/collections"
  ansible-doc -t filter ansible.utils.ipaddr >/dev/null
else
  kolla-ansible install-deps
fi

# Reuse credentials on retries. kolla-genpwd fills empty values.
sudo install -d -o "$USER" -g "$USER" /etc/kolla /etc/kolla/globals.d
for file in globals.yml passwords.yml; do
  if [ ! -e "/etc/kolla/$file" ]; then
    cp "$share/etc_examples/kolla/$file" /etc/kolla/
  fi
done
cp "$share/ansible/inventory/all-in-one" ~/
chmod 600 /etc/kolla/passwords.yml
cp 10-base.yml /etc/kolla/globals.d/
kolla-genpwd
kolla-ansible bootstrap-servers -i ./all-in-one
# The default quay.io/openstack.kolla images are for lab use only.
kolla-ansible prechecks -i ./all-in-one --use-test-images
kolla-ansible deploy -i ./all-in-one
kolla-ansible post-deploy -i ./all-in-one
GUEST

# Keep the CLI and credentials on the host. A failed transfer preserves the last profile.
install -d -m 700 private
profile=$(mktemp private/clouds.XXXXXX)
trap 'rm -f "$profile"' EXIT
ssh "$guest" sudo cat /etc/kolla/clouds.yaml > "$profile"
test -s "$profile"
mv "$profile" private/clouds.yaml
trap - EXIT
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install python-openstackclient -c https://releases.openstack.org/constraints/upper/2026.1
export OS_CLIENT_CONFIG_FILE="$PWD/private/clouds.yaml" OS_CLOUD=kolla-admin
openstack compute service list

# Stop on API errors. Only create resources missing from a successful listing.
missing() {
  local names
  names=$(openstack "$1" list -f value -c Name) || exit 1
  ! grep -Fxq "$2" <<< "$names"
}

if missing image debian-13; then
  # Only copy the image if this user cannot read it, because sudo may stop to ask for a password.
  if [ ! -r "$image" ]; then
    copy=$(mktemp private/debian.XXXXXX)
    trap 'rm -f "$copy"' EXIT
    sudo install -m 600 -o "$(id -un)" "$image" "$copy"
    image=$copy
  fi
  openstack image create debian-13 --public --disk-format qcow2 --container-format bare --file "$image"
fi
status=$(openstack image show debian-13 -f value -c status)
if [ "$status" != active ]; then
  echo "Image debian-13 is $status. Check the upload before retrying. See docs/01-openstack.md." >&2
  exit 1
fi
if missing flavor lab.small; then openstack flavor create lab.small --vcpus 1 --ram 2048 --disk 10; fi

# Prints the ID of the only match, or nothing if the name is unused.
only_id() { # KIND NAME
  local ids
  ids=$(openstack "$1" list --name "$2" -f value -c ID) || exit 1
  if [[ $ids == *$'\n'* ]]; then
    echo "More than one $1 is named $2. See docs/01-openstack.md." >&2
    exit 1
  fi
  echo "$ids"
}

# Sets both IDs. An existing first-subnet must belong to first-net and have the lab range.
read_network() {
  local owner cidr
  network_id=$(only_id network first-net)
  subnet_id=$(only_id subnet first-subnet)
  if [ -z "$subnet_id" ]; then return; fi
  owner=$(openstack subnet show "$subnet_id" -f value -c network_id)
  cidr=$(openstack subnet show "$subnet_id" -f value -c cidr)
  if [ -z "$network_id" ] || [ "$owner" != "$network_id" ] || [ "$cidr" != "$subnet_range" ]; then
    echo "first-subnet $subnet_id must belong to first-net and use $subnet_range. See docs/01-openstack.md." >&2
    exit 1
  fi
}

subnet_range=192.168.236.0/24
read_network
if [ -z "$network_id" ]; then network_id=$(openstack network create first-net -f value -c id); fi
if [ -z "$subnet_id" ]; then
  openstack subnet create first-subnet --network "$network_id" --subnet-range "$subnet_range"
fi
read_network
if [ -z "$network_id" ] || [ -z "$subnet_id" ]; then
  echo "first-net or first-subnet is missing after setup. See docs/01-openstack.md." >&2
  exit 1
fi
echo "Ready for Horizon. Follow docs/01-openstack.md from Open Horizon."
