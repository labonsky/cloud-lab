# 3 · Bare metal

**Complete.** Ironic provisioned Debian through Redfish and PXE. SSH confirmed Debian 13.8, completed cloud-init, two CPUs, about 4 GiB RAM and a 20 GiB disk. Releasing the test instance returned the node to `available`. The original Horizon instance stayed ACTIVE.

- Use the existing [OpenStack deployment](01-openstack.md). From Fish, enter `bash` in the repository root. Keep the host shell open.
- These are first-run steps. On a repeat, reuse existing guests, networks, images and registrations. For an available node, restore the bridge address, emulator and CLI environment, then skip to [scheduling](#check-scheduling).
- Keep credentials, emulator files and logs in the ignored `private/` directory. Stop at failed checks. A timeout ends local waiting and may leave the cloud operation running.

## Enable Ironic

On the host, read the management addresses from the existing setup. For `net`, enter the first three octets of the second /24 in `subnets_free` in [host/lab.sh](../host/lab.sh), without a trailing dot.

```bash
export LIBVIRT_DEFAULT_URI=qemu:///system
cloud=$(source host/lab.sh && spec cloud01 && echo "lab@$address")
bmc=$(ip -4 -o addr show dev virbr-lab | awk '{split($4,a,"/"); print a[1]; exit}')
read -rp 'Provider prefix (three octets) ' net
scp kolla/globals.d/20-ironic.yml "$cloud:" && ssh "$cloud"
```

On the controller, verify both Ironic Python Agent (IPA) files. Continue only after two `OK` results.

```bash
source ~/kolla/bin/activate && cd ~
mkdir -p /etc/kolla/config/ironic
(
  set -e
  cd /etc/kolla/config/ironic
  url=https://tarballs.opendev.org/openstack/ironic-python-agent/dib/files
  for ext in kernel initramfs; do
    file=ipa-debian-stable-2026.1.$ext
    curl -fsSLO --max-time 600 "$url/$file"
    curl -fsSLO --max-time 600 "$url/$file.sha256"
    sha256sum -c "$file.sha256"
    mv "$file" "ironic-agent.$ext"
  done
)
```

If Ansible cannot find `ansible.utils.ipaddr`, check `ansible-config dump | grep COLLECTIONS_PATH`. The bundled collections were outside the default path. Repeat the export in new controller shells. Use the test image flag only for prechecks.

```bash
export ANSIBLE_COLLECTIONS_PATH="$HOME/kolla-collections:$HOME/.ansible/collections:/usr/share/ansible/collections"
cp ~/20-ironic.yml /etc/kolla/globals.d/ &&
  kolla-ansible prechecks -i ./all-in-one --use-test-images
```

Before deployment, removing the staged override cancels the change. Deploy only after prechecks pass. Deployment can restart services. Inspect the API, conductor, HTTP, TFTP and compute containers, then return to the host.

```bash
kolla-ansible deploy -i ./all-in-one &&
  sudo docker ps -a --format '{{.Names}} {{.Status}}' | grep -E 'ironic|nova_compute'
sudo docker exec openvswitch_vswitchd ovs-vsctl list-ports br-ex
exit
```

## Connect the provisioning network

Confirm `prov0` is a port on `br-ex`. Put the provider address on the bridge. Keep the default route on management. The bridge can show `UNKNOWN` with a valid connected route.

```bash
ssh "$cloud" "sudo ip link set br-ex up &&
  sudo ip address replace $net.1/24 dev br-ex && ip route"
```

Reapply after a reboot or bridge recreation. To undo, remove that address with `sudo ip address del PROVIDER_GATEWAY/24 dev br-ex` on the controller and restore the previous link state.

## Restrict Redfish to the test guest

On the host, create the empty VM only once. Leave it off. Ironic controls power.

```bash
sudo apt install python3-libvirt
sudo host/lab.sh create bm01
python3 -m venv --system-site-packages .venv-bmc
.venv-bmc/bin/pip install sushy-tools
```

- The emulator has no authentication. Bind only to the lab management address and allow only the target libvirt UUID. Anyone who can reach the listener can control that target. A trailing space in that string produced an empty Systems collection.
- Run one emulator. Keep this shell open through release. If a copy is already listening, verify it before starting another.

```bash
uuid=$(virsh domuuid bm01 | tr -d '[:space:]')
mac=$(virsh domiflist bm01 | awk '$3=="lab-provider" {print $5}')
printf "SUSHY_EMULATOR_ALLOWED_INSTANCES = ['%s']\n" "$uuid" > private/sushy.conf
.venv-bmc/bin/sushy-emulator --config "$PWD/private/sushy.conf" \
  --interface "${bmc:?missing management address}" --port 8000 --libvirt-uri qemu:///system \
  >private/sushy.log 2>&1 &
emulator=$!
```

Verify from the controller. Require exactly one member matching `$uuid`. Confirm power off, UEFI and PXE before enrolment. If the list is empty, check the UUID and restart the emulator after correcting the file.

```bash
systems="http://$bmc:8000/redfish/v1/Systems"
ssh "$cloud" "curl -fsS --max-time 10 $systems" | python3 -m json.tool
ssh "$cloud" "curl -fsS --max-time 10 $systems/$uuid" | python3 -m json.tool
```

## Select the right scope

```bash
source .venv/bin/activate
export OS_CLIENT_CONFIG_FILE="$PWD/private/clouds.yaml" OS_CLOUD=kolla-admin
pip install python-ironicclient -c https://releases.openstack.org/constraints/upper/2026.1
bm() { openstack --os-cloud kolla-admin-system baremetal "$@"; }
openstack endpoint list --service baremetal
bm driver list
bm node list
```

The project token failed the hardware policy check. The existing system profile resolved it without changing roles. Check for the Redfish driver. Keep project scope for Neutron, Glance and Nova.

## Prepare Neutron and Glance

Use a shared flat network in this isolated lab. Neutron supplies DHCP. The network name must match `ironic_cleaning_network`. Skip resources already present.

```bash
openstack network create baremetal --share --provider-network-type flat --provider-physical-network physnet1
openstack subnet create baremetal --network baremetal --subnet-range "$net.0/24" \
  --gateway "$net.1" --allocation-pool "start=$net.100,end=$net.199"
scp "$cloud:/etc/kolla/config/ironic/ironic-agent.*" private/
openstack image create ipa-kernel --public --disk-format aki --container-format aki \
  --file private/ironic-agent.kernel
openstack image create ipa-ramdisk --public --disk-format ari --container-format ari \
  --file private/ironic-agent.initramfs
openstack image list
```

## Enrol and prepare the target

Confirm both IPA images are active. Use the libvirt UUID for Redfish and the Ironic node UUID for the provisioning port.

```bash
kernel=$(openstack image show ipa-kernel -f value -c id)
ramdisk=$(openstack image show ipa-ramdisk -f value -c id)
bm node create --name bm01 --driver redfish --resource-class lab \
  --boot-interface ipxe --deploy-interface direct --network-interface flat \
  --driver-info redfish_address="http://$bmc:8000" \
  --driver-info redfish_system_id="/redfish/v1/Systems/$uuid" \
  --driver-info deploy_kernel="$kernel" --driver-info deploy_ramdisk="$ramdisk" \
  --property cpu_arch=x86_64 --property cpus=2 --property memory_mb=4096 --property local_gb=19 \
  --property capabilities=boot_mode:uefi
node=$(bm node show bm01 -f value -c uuid)
bm port create "$mac" --physical-network physnet1 --node "$node"
bm port list --node "$node"
bm node validate "$node"
```

**Cleaning can erase disks.** Verify the target, MAC, power and management checks before allowing `enroll → manageable → available`. Use only the disposable disk.

```bash
bm node manage "$node" --wait 600 &&
  bm node provide "$node" --wait 2400
bm node show "$node" -c provision_state -c maintenance -c last_error
```

## Check scheduling

The first scheduling request failed with `NoValidHost`. Both compute services were up. The scheduler reported zero Placement candidates. A later check showed one free `CUSTOM_LAB` unit and one candidate. A replacement succeeded with the same flavor. The earlier cause remains unconfirmed.

```bash
openstack compute service list --service nova-compute
openstack hypervisor list
NODE_ID=$(bm node show bm01 -f value -c uuid)
export NODE_ID
python - <<'PY'
import os
import openstack
session = openstack.connect(cloud="kolla-admin").session
url = session.get_endpoint(service_type="placement").rstrip("/")
node = os.environ["NODE_ID"]
paths = [f"/resource_providers/{node}/{key}" for key in ("inventories", "usages", "traits")]
for path in paths + ["/allocation_candidates?resources=CUSTOM_LAB:1"]:
    result = session.get(url + path, headers={"OpenStack-API-Version": "placement 1.17"}, timeout=15)
    print(path, result.json())
PY
```

This SDK check works without the resource provider CLI. Require the node in `allocation_requests` before boot. This tests the custom resource alone. Nova can add constraints.

## Deploy and verify Debian

Create the test flavor and key only once. The flavor requests a whole node and zero standard VM resources.

```bash
openstack flavor create lab.metal --vcpus 2 --ram 4096 --disk 19 \
  --property resources:CUSTOM_LAB=1 --property resources:VCPU=0 \
  --property resources:MEMORY_MB=0 --property resources:DISK_GB=0
openstack keypair create lab --public-key ~/.ssh/id_ed25519.pub
```

Request only the server ID to avoid printing generated credentials. Use the same shell through cleanup.

```bash
server=$(openstack server create metal-1 --flavor lab.metal --image debian-13 \
  --network baremetal --key-name lab --use-config-drive -f value -c id)
echo "$server"
openstack server show "$server" -c status -c addresses
bm node show bm01 -c provision_state -c instance_uuid -c last_error
```

- Repeat the two show commands while building. On `ERROR`, inspect `openstack server show "$server" -c fault` privately. Check scheduler messages at the failure time. Remove only the confirmed failed request by ID before retrying.
- For PXE failures, inspect DHCP and TFTP on `prov0` and Ironic logs in the controller’s `kolla_logs` volume.
- Require Nova `ACTIVE`, Ironic `active` and matching instance UUIDs. Replace `ADDRESS` with the assigned IP. Confirm Debian, disk layout and cloud-init through the controller.

```bash
timeout 60s ssh -J "$cloud" debian@ADDRESS \
  'hostname; cat /etc/os-release; nproc; free -h; lsblk; cloud-init status'
```

## Release the test instance

**Release can erase the deployed disk.** Check the server ID and save any needed data first. Leave the node registered.

```bash
[[ -n $server && $(bm node show bm01 -f value -c instance_uuid) == "$server" ]] &&
  timeout 1800s openstack server delete "$server" --wait
bm node show bm01 -c provision_state -c last_error
openstack server list
```

- Wait for `available` before stopping the emulator. Delete only the test resources you created with `openstack flavor delete lab.metal` and `openstack keypair delete lab`. Keep the shared network and IPA images for reuse.
- Stop the emulator with `kill "$emulator"` in the original shell after confirming its job with `jobs -l`. Restart it before using the node again.
- Optional retirement from `available` requires a running emulator. Run `bm node manage bm01 --wait 600 && bm node delete bm01` before stopping it. Only then use `sudo host/lab.sh delete bm01` to remove the VM and its disk.
