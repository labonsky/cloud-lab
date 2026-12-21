# 02 Launch a tenant VM on OpenStack

**Goal** — Deploy OpenStack 2026.1 on cloud01 using the [Kolla Ansible quick start](https://docs.openstack.org/kolla-ansible/2026.1/user/quickstart.html) and [Debian Trixie images](https://docs.openstack.org/kolla/2026.1/support_matrix). Run these commands only on the fresh disposable cloud01 as a sudo-capable user. Use a private working directory and retain it between sessions.

**LLM task**

> Trace this server UUID through Nova, Placement, Neutron, Glance and libvirt. Label each link observed or inferred. Propose one read-only check for the first missing link.

**Lead decision** — Explain why ACTIVE alone cannot prove a usable guest. Identify which team should investigate a missing port or unavailable compute host.

```bash
umask 077
mkdir -p ~/kolla-lab && cd ~/kolla-lab
sudo apt update
sudo apt install git python3-dev python3-venv libffi-dev gcc libssl-dev libdbus-glib-1-dev
python3 -m venv ~/kolla-lab/venv
source ~/kolla-lab/venv/bin/activate
python -m pip install -U pip
python -m pip install git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
kolla-ansible install-deps
sudo install -d -m 0700 -o "$USER" -g "$(id -gn)" /etc/kolla
cp -r "$VIRTUAL_ENV/share/kolla-ansible/etc_examples/kolla/." /etc/kolla/
cp "$VIRTUAL_ENV/share/kolla-ansible/ansible/inventory/all-in-one" .
kolla-genpwd
ip -br addr
```

Generate passwords once. Merge lab/globals.example.yml into /etc/kolla/globals.yml, avoiding duplicate keys. Replace ens3 and ens4 with verified guest interface names. Management must retain SSH and reach the reserved free VIP on its subnet. The external NIC must be up, unnumbered and separate. Stop if uncertain. Record the resolved Kolla Git commit, dependency versions and pulled image digests privately.

```bash
kolla-ansible bootstrap-servers -i ./all-in-one
kolla-ansible prechecks -i ./all-in-one
kolla-ansible deploy -i ./all-in-one
kolla-ansible post-deploy -i ./all-in-one
python3 -m venv ~/kolla-lab/client
source ~/kolla-lab/client/bin/activate
python -m pip install python-openstackclient -c https://releases.openstack.org/constraints/upper/2026.1
export OS_CLIENT_CONFIG_FILE=/etc/kolla/clouds.yaml
export OS_CLOUD=kolla-admin
openstack compute service list
openstack hypervisor list
openstack network agent list
```

Use the admin profile actually generated in clouds.yaml. Keep credentials private. Return to the deployment venv for Kolla commands. Skip the sample resource script. Upload the verified Debian generic cloud image and create a small flavor. Set up a dedicated lab project and member account with quota. Share the image with that project and provide a separate member profile. Run the following in that project with the correct image and flavor IDs.

```bash
openstack network create manual-net
openstack subnet create --network manual-net --subnet-range 192.168.236.0/24 manual-subnet
openstack server create --wait --network manual-net --image "$IMAGE_ID" --flavor "$FLAVOR_ID" manual-debian
openstack server show manual-debian
openstack console log show manual-debian
```

**Pass** — Confirm a private address and Debian boot completion in the console. Match the VM UUID to its libvirt domain on cloud01 and confirm KVM acceleration. Trace Keystone, Nova, Placement, Glance, Neutron and libvirt. An ACTIVE status alone is insufficient. If scheduling fails inspect compute registration, inventory and nested virtualization. If the console is blank verify serial logging. Restore the clean checkpoint if necessary.

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
