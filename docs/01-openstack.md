# 1 · Boot Debian in OpenStack

## Goal

Launch one instance from Horizon. You only need the Debian host and `cloud01`.

## Commands

### Debian host

Connect over Tailscale SSH. In Zellij, start `bash` if you use Fish.

```bash
sudo apt update
sudo apt install qemu-system-x86 qemu-utils ovmf libvirt-daemon-system libvirt-clients \
  virtinst cloud-image-utils curl git python3-venv
sudo usermod -aG libvirt "$USER"
git clone https://github.com/labonsky/cloud-lab.git
```

Start a fresh login and a new Zellij session for the new group to apply. Run all host commands from the `cloud-lab` folder. The lab VMs only accept an SSH key. Tailscale SSH does not create one, so make sure this host has its own:

```bash
[ -f ~/.ssh/id_ed25519.pub ] || ssh-keygen -t ed25519
host/lab.sh check
```

Fix every `FAIL` line before going on. If nested virtualization is off, enable it for `kvm_amd` or `kvm_intel` and reboot at a convenient time.

```bash
sudo host/lab.sh create cloud01
```

Once the VM accepts SSH, check the guest.

```bash
ssh lab@10.77.0.11 'cloud-init status --wait; ls -l /dev/kvm; ip -br addr'
```

Look for `status: done`, `/dev/kvm`, `mgmt0` with an address and `prov0` without one. Stop if KVM is missing.

### Deploy Kolla

Copy the settings over first, from the host:

```bash
scp -r kolla/globals.d lab@10.77.0.11:
ssh lab@10.77.0.11
```

Then on `cloud01`:

```bash
sudo apt update
sudo apt install -y python3-dev libffi-dev gcc libssl-dev libdbus-glib-1-dev
python3 -m venv ~/kolla && source ~/kolla/bin/activate
pip install -U pip
pip install git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
kolla-ansible install-deps
sudo install -d -o "$USER" -g "$USER" /etc/kolla /etc/kolla/globals.d
cp -r ~/kolla/share/kolla-ansible/etc_examples/kolla/* /etc/kolla/
cp ~/kolla/share/kolla-ansible/ansible/inventory/all-in-one ~/
cp ~/globals.d/10-base.yml /etc/kolla/globals.d/10-base.yml
kolla-genpwd    # once only
cd ~
kolla-ansible bootstrap-servers -i all-in-one
kolla-ansible prechecks -i all-in-one
kolla-ansible deploy -i all-in-one
kolla-ansible post-deploy -i all-in-one
```

### Prepare the first image

Return to the host with `exit`. Install the CLI once and load the admin profile.

```bash
mkdir -p private && chmod 700 private
ssh lab@10.77.0.11 sudo cat /etc/kolla/clouds.yaml > private/clouds.yaml
python3 -m venv .venv && source .venv/bin/activate
pip install python-openstackclient -c https://releases.openstack.org/constraints/upper/2026.1
export OS_CLIENT_CONFIG_FILE=$PWD/private/clouds.yaml OS_CLOUD=kolla-admin
openstack compute service list
openstack image create debian-13 --public --disk-format qcow2 --container-format bare \
  --file /var/lib/libvirt/images/cloud-lab/debian-13-generic-amd64.qcow2
openstack flavor create lab.small --vcpus 1 --ram 2048 --disk 10
openstack network create first-net
openstack subnet create first-subnet --network first-net --subnet-range 192.168.236.0/24
```

### Open Horizon

On your **workstation**, replace `USER` with your Debian login and `HOST` with the host's Tailscale name. Leave this tunnel open.

```bash
ssh -N -L 8080:10.77.0.20:80 USER@HOST
```

Visit [Horizon](http://127.0.0.1:8080/). Use `admin`, domain `Default` if prompted, and the admin password from the host's `private/clouds.yaml`. Select the admin project.

1. In **Project → Compute → Instances**, choose **Launch Instance**.
2. Name it `first-vm`. Choose the `debian-13` image. If you see **Create New Volume**, choose **No**.
3. Pick `lab.small` and `first-net`. Launch and open the instance's **Log** tab.

## Troubleshooting

If prechecks say the clock is not synchronized, wait a minute and run them again. If the dashboard is unreachable, run `curl -I http://10.77.0.20/` on the host to separate a tunnel issue from a Kolla issue. For a failed launch, inspect `openstack server show first-vm`. Record any fix here.

## Verification

Look for Debian's login prompt or cloud-init completion in the log. This exercises the guest without a floating IP or SSH login. Keep the image and flavor for [operations](02-operations.md). To remove just this instance, run `openstack server delete --wait first-vm`.

**Observed result** — pending.
