#!/usr/bin/env bash
# Run as your normal user on the Debian host after creating cloud01.
set -euo pipefail
cd "$(dirname "$0")/.."
guest=lab@10.77.0.11
image=/var/lib/libvirt/images/cloud-lab/debian-13-generic-amd64.qcow2
if (( EUID == 0 )); then echo "Run without sudo." >&2; exit 1; fi

# Wait for the guest's first boot before touching apt. Only cloud01 runs Kolla.
scp -o ConnectionAttempts=60 kolla/globals.d/10-base.yml "$guest:"
ssh "$guest" 'bash -se' <<'GUEST'
cd "$HOME"
# Code 2 means first boot finished with warnings. Continue, because later steps check what they need.
code=0
cloud-init status --wait || code=$?
if [ "$code" -eq 2 ]; then
  echo "cloud-init reported warnings. Continuing. Details: cloud-init status --long" >&2
elif [ "$code" -ne 0 ]; then
  echo "First boot failed. Run 'cloud-init status --long' on cloud01, then rebuild it." >&2
  exit 1
fi
if [ "$(hostname -s)" != cloud01 ] || [ ! -c /dev/kvm ]; then
  echo "Expected cloud01 with /dev/kvm. Check nested virtualization on the host." >&2
  exit 1
fi
ip -br addr show mgmt0
ip link show prov0
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y git python3-venv python3-dev libffi-dev gcc libssl-dev libdbus-glib-1-dev </dev/null
python3 -m venv ~/kolla
source ~/kolla/bin/activate
if ! command -v kolla-ansible >/dev/null; then
  pip install git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
fi
kolla-ansible install-deps

# Reuse credentials on retries. kolla-genpwd fills empty values.
sudo install -d -o "$USER" -g "$USER" /etc/kolla /etc/kolla/globals.d
share=~/kolla/share/kolla-ansible
for file in globals.yml passwords.yml; do
  if [ ! -e "/etc/kolla/$file" ]; then
    cp "$share/etc_examples/kolla/$file" /etc/kolla/
  fi
done
cp "$share/ansible/inventory/all-in-one" ~/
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
ssh "$guest" sudo cat /etc/kolla/clouds.yaml > private/clouds.yaml.tmp
test -s private/clouds.yaml.tmp
mv private/clouds.yaml.tmp private/clouds.yaml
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
if [ "$(openstack image show debian-13 -f value -c status)" != active ]; then
  cat >&2 <<'HELP'
The debian-13 image is incomplete, probably from an interrupted upload. Delete it, then rerun this script:
  source .venv/bin/activate
  OS_CLIENT_CONFIG_FILE=private/clouds.yaml OS_CLOUD=kolla-admin openstack image delete debian-13
HELP
  exit 1
fi
if missing flavor lab.small; then openstack flavor create lab.small --vcpus 1 --ram 2048 --disk 10; fi
if missing network first-net; then openstack network create first-net; fi
if missing subnet first-subnet; then
  openstack subnet create first-subnet --network first-net --subnet-range 192.168.236.0/24
fi
echo "Ready for Horizon. Follow docs/01-openstack.md from Open Horizon."
