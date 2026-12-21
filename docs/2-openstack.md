# 2 · OpenStack

**Goal:** a working cloud on `cloud01`, and a test that proves a VM really booted.

## Deploy, on cloud01

Copy the settings over first, from the host:

```bash
scp -r kolla/globals.d lab@10.77.0.11:
ssh lab@10.77.0.11
```

Then on `cloud01`:

```bash
sudo apt install -y python3-dev libffi-dev gcc libssl-dev libdbus-glib-1-dev
python3 -m venv ~/kolla && source ~/kolla/bin/activate
pip install -U pip
pip install git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
kolla-ansible install-deps
sudo install -d -o "$USER" -g "$USER" /etc/kolla /etc/kolla/globals.d
cp ~/kolla/share/kolla-ansible/etc_examples/kolla/* /etc/kolla/
cp ~/kolla/share/kolla-ansible/ansible/inventory/all-in-one ~/
cp ~/globals.d/10-base.yml /etc/kolla/globals.d/
kolla-genpwd    # once only
cd ~
kolla-ansible bootstrap-servers -i all-in-one
kolla-ansible prechecks -i all-in-one
kolla-ansible deploy -i all-in-one
kolla-ansible post-deploy -i all-in-one
```

## Use it, from the host

```bash
mkdir -p private && chmod 700 private
ssh lab@10.77.0.11 sudo cat /etc/kolla/clouds.yaml > private/clouds.yaml
python3 -m venv .venv && source .venv/bin/activate
pip install python-openstackclient python-ironicclient -c https://releases.openstack.org/constraints/upper/2026.1
export OS_CLIENT_CONFIG_FILE=$PWD/private/clouds.yaml OS_CLOUD=kolla-admin
openstack compute service list
openstack image create debian-13 --public --disk-format qcow2 --container-format bare \
  --file /var/lib/libvirt/images/cloud-lab/debian-13-generic-amd64.qcow2
openstack flavor create lab.small --vcpus 1 --ram 2048 --disk 10
```

## Boot a VM and check it

Needs [Terraform](https://developer.hashicorp.com/terraform/install) on the host.

```bash
export TF_VAR_image_id=$(openstack image show debian-13 -f value -c id)
export TF_VAR_flavor_id=$(openstack flavor show lab.small -f value -c id)
terraform -chdir=tenant init
terraform -chdir=tenant apply
python3 checks/boot.py "$(terraform -chdir=tenant output -raw server_id)"
```

`ACTIVE` only means Nova started a VM. The check also waits for a line that Debian prints at the end of its first boot. Confirm hardware acceleration too:

```bash
ssh lab@10.77.0.11 "sudo docker exec nova_libvirt virsh list --all --uuid"
ssh lab@10.77.0.11 "ps -eo args | grep -m1 '[a]ccel'"
```

The UUID should match the server, and the second command should mention `kvm`.

## Take the compute node out for maintenance

```bash
openstack compute service set --disable --disable-reason maintenance cloud01 nova-compute
openstack server create blocked --flavor lab.small --image debian-13 --network debian-lab --wait
openstack server show blocked -c status -c fault
openstack server list
```

Expect `blocked` to fail with "No valid host" while the Terraform VM keeps running. Then recover:

```bash
openstack compute service set --enable cloud01 nova-compute
openstack server delete blocked --wait
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab
python3 checks/boot.py "$(terraform -chdir=tenant output -raw server_id)"
```

Be able to explain how this differs from the node failing.

**Done when** the boot check passes, `terraform -chdir=tenant plan` shows no changes, a destroy and second apply passes too, and scheduling works again after maintenance.

**Undo:** `terraform -chdir=tenant destroy`. To start over, rebuild `cloud01`.

## Result

- Date, commit and Kolla version:
- What I saw:
- What I learned:
