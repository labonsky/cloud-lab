# 2 · Operate the cloud

## Goal

Recreate a tenant workload with Terraform. Observe what happens when the only compute node stops accepting new work.

## Commands

From the repository root on the host, use Bash and [install Terraform](https://developer.hashicorp.com/terraform/install) if needed. Restore the CLI environment in each new shell.

```bash
source .venv/bin/activate
export OS_CLIENT_CONFIG_FILE=$PWD/private/clouds.yaml OS_CLOUD=kolla-admin
openstack project list
openstack network list
openstack quota show
```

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

### Take the compute node out for maintenance

```bash
openstack compute service list --service nova-compute
openstack compute service set --disable --disable-reason maintenance cloud01 nova-compute
openstack server create blocked --flavor lab.small --image debian-13 --network debian-lab --wait
openstack server show blocked -c status -c fault
openstack server list
```

Use the compute hostname from the list if it differs from `cloud01`. Expect `blocked` to fail with "No valid host" while the Terraform VM keeps running. Then recover:

```bash
openstack compute service set --enable cloud01 nova-compute
openstack server delete blocked --wait
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab
python3 checks/boot.py "$(terraform -chdir=tenant output -raw server_id)"
```

Be able to explain how this differs from the node failing.

## Troubleshooting

If the boot check fails, inspect `openstack console log show debian13-test`. If maintenance is interrupted, re-enable scheduling before retrying.

## Verification

Record the fault, the successful boot check and a clean `terraform -chdir=tenant plan`. Remove the Terraform resources with `terraform -chdir=tenant destroy` when finished.

For more practice, create a project and user in Horizon and change a quota. Explore routers and floating IPs once you have an external tenant network. Try volume snapshots after enabling Cinder. Neither extension is required for the next project.

**Observed result** — pending.
