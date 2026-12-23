# 3 · Bare metal

Provision `bm01` with Debian using Ironic, Redfish and PXE.

## Enable Ironic

- From the host, copy the configuration and connect.

```bash
scp kolla/globals.d/20-ironic.yml lab@10.77.0.11:
ssh lab@10.77.0.11
```

- On `cloud01`, download and verify the agent kernel and initramfs.

```bash
source ~/kolla/bin/activate && cd ~
mkdir -p /etc/kolla/config/ironic
(
  set -e
  cd /etc/kolla/config/ironic
  url=https://tarballs.opendev.org/openstack/ironic-python-agent/dib/files
  for ext in kernel initramfs; do
    file=ipa-debian-stable-2026.1.$ext
    curl -fsSLO "$url/$file"
    curl -fsSLO "$url/$file.sha256"
    sha256sum -c "$file.sha256"
    mv "$file" "ironic-agent.$ext"
  done
)
```

- Continue only if both checks print `OK`.

```bash
cp ~/20-ironic.yml /etc/kolla/globals.d/
kolla-ansible prechecks -i all-in-one &&
  kolla-ansible deploy -i all-in-one
```

- Make Ironic reachable on the isolated provider network.

```bash
sudo ip link set br-ex up
sudo ip address replace 10.78.0.1/24 dev br-ex
ip -br addr show br-ex
```

- Reapply the address after rebooting `cloud01` or recreating `br-ex`.
- Run `exit` to return to the host.

## Create the node on the host

```bash
sudo apt install python3-libvirt
sudo host/lab.sh create bm01
python3 -m venv --system-site-packages .venv-bmc
.venv-bmc/bin/pip install sushy-tools
.venv-bmc/bin/sushy-emulator --interface 10.77.0.1 --port 8000 --libvirt-uri qemu:///system
```

- Keep the emulator running. It has no password, so bind only to `10.77.0.1`.

## Enrol the node

- Use a second host Bash session in the repo root.

```bash
source .venv/bin/activate
export OS_CLIENT_CONFIG_FILE=$PWD/private/clouds.yaml OS_CLOUD=kolla-admin
pip install python-ironicclient -c https://releases.openstack.org/constraints/upper/2026.1
openstack network create baremetal --share --provider-network-type flat --provider-physical-network physnet1
openstack subnet create baremetal --network baremetal --subnet-range 10.78.0.0/24 \
  --gateway 10.78.0.1 --allocation-pool start=10.78.0.100,end=10.78.0.199
```

- Upload the verified agent files to Glance.

```bash
scp "lab@10.77.0.11:/etc/kolla/config/ironic/ironic-agent.*" private/
kernel=$(openstack image create ipa-kernel --public --disk-format aki --container-format aki \
  --file private/ironic-agent.kernel -f value -c id)
ramdisk=$(openstack image create ipa-ramdisk --public --disk-format ari --container-format ari \
  --file private/ironic-agent.initramfs -f value -c id)
```

- Register `bm01` and its provisioning port in the same shell.

```bash
openstack baremetal node create --name bm01 --driver redfish --resource-class lab \
  --boot-interface ipxe --deploy-interface direct --network-interface flat \
  --driver-info redfish_address=http://10.77.0.1:8000 \
  --driver-info redfish_system_id=/redfish/v1/Systems/$(virsh -c qemu:///system domuuid bm01) \
  --driver-info deploy_kernel=$kernel --driver-info deploy_ramdisk=$ramdisk \
  --property cpu_arch=x86_64 --property cpus=2 --property memory_mb=4096 --property local_gb=19 \
  --property capabilities=boot_mode:uefi
openstack baremetal port create 52:54:00:77:21:00 --physical-network physnet1 \
  --node $(openstack baremetal node show bm01 -f value -c uuid)
```

- Validate the node and make it available.

```bash
openstack baremetal node validate bm01
openstack baremetal node manage bm01 --wait
openstack baremetal node provide bm01 --wait
```

## Deploy Debian

- Wait for Nova to see `bm01` before requesting `lab.metal`.
- Watch with `virsh -c qemu:///system console bm01` in another host terminal.

```bash
openstack flavor create lab.metal --vcpus 2 --ram 4096 --disk 19 \
  --property resources:CUSTOM_LAB=1 --property resources:VCPU=0 \
  --property resources:MEMORY_MB=0 --property resources:DISK_GB=0
openstack keypair create lab --public-key ~/.ssh/id_ed25519.pub
openstack server create metal-1 --flavor lab.metal --image debian-13 --network baremetal \
  --key-name lab --use-config-drive --wait
openstack baremetal node show bm01 -c provision_state -c instance_uuid
openstack server show metal-1 -c addresses
```

- Confirm `bm01` is `active`.
- Replace `ADDRESS` with the server IP. Verify Debian through `cloud01`.

```bash
ssh -J lab@10.77.0.11 debian@ADDRESS 'cat /etc/os-release; hostname'
```

## Troubleshooting

- On `cloud01`, check DHCP and PXE with `sudo tcpdump -ni prov0 port 67 or port 69`.
- Inspect `/var/log/kolla/ironic/` in the `kolla_logs` Docker volume.

## Release and retire

- Delete the instance and wait for `bm01` to return to `available`.

```bash
openstack server delete metal-1 --wait
openstack baremetal node show bm01 -c provision_state
```

- To retire `bm01`, unregister it first.

```bash
openstack baremetal node manage bm01 --wait &&
  openstack baremetal node delete bm01
```

- Stop the emulator before deleting the VM and its disk with `sudo host/lab.sh delete bm01`.

**Observed result** — pending.
