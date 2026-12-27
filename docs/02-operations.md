# 2 · Operate the cloud

Test scheduling during maintenance.

## Boot and verify

- Install [Terraform](https://developer.hashicorp.com/terraform/install) on the host.
- Load the CLI profile from the repo root in each Bash session.

```bash
source .venv/bin/activate
export OS_CLIENT_CONFIG_FILE="$PWD/private/clouds.yaml" OS_CLOUD=kolla-admin
```

- Boot `debian13-test` with [Terraform](../tenant/main.tf).

```bash
terraform -chdir=tenant init
terraform -chdir=tenant validate
terraform -chdir=tenant plan
```

- For the first deployment, expect one instance to add and no changes or deletions. Stop if the plan differs.

```bash
terraform -chdir=tenant apply
server=$(terraform -chdir=tenant output -raw server_id)
python3 tenant/boot.py "$server"
```

- Nova may report `ACTIVE` early. The [check](../tenant/boot.py) waits for `LAB_DEBIAN_READY` from cloud-init.
- On failure, run `openstack console log show debian13-test`.
- Check the server’s domain for `type='kvm'`.

```bash
ssh lab@10.77.0.11 sudo docker exec nova_libvirt virsh dumpxml "$server" | grep '<domain type'
```

## Pause scheduling

- Confirm `cloud01` is the compute host.

```bash
openstack compute service list --service nova-compute
```

- Disable scheduling. Expect the request for `blocked` to fail.

```bash
openstack compute service set --disable --disable-reason maintenance cloud01 nova-compute
openstack server create blocked --flavor lab.small --image debian-13 --network first-net --wait
```

- Check the fault and the running VM.

```bash
openstack server show blocked -c status -c fault
openstack server list
```

- **Always re-enable scheduling**, including after unexpected failures.

```bash
openstack compute service set --enable cloud01 nova-compute
```

- If `blocked` exists, remove it with `openstack server delete blocked --wait`.

## Prove recovery

- Replace the Terraform VM and verify the new boot.

```bash
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab
python3 tenant/boot.py "$(terraform -chdir=tenant output -raw server_id)"
terraform -chdir=tenant plan
```

- Expect a clean plan.
- Record the fault, existing VM status and new boot result.
- Review the plan before confirming removal of the Terraform VM.

```bash
terraform -chdir=tenant destroy && openstack server list
```

## Verified on the lab

- Before maintenance, Nova scheduler, conductor and compute were enabled and up. The Horizon instance was ACTIVE.
- Terraform 1.17.3 ran on the Debian host (linux_amd64).
- Terraform validation passed with OpenStack provider 3.6.0. The plan and apply agreed on one addition, zero changes and zero deletions.
- `debian13-test` was ACTIVE and printed `LAB_DEBIAN_READY`. The check took 1.6 seconds from invocation.
- The running domain in `nova_libvirt` showed `type='kvm'`, confirming nested KVM.
- With the only compute service disabled and up, both existing instances stayed ACTIVE. `blocked` entered ERROR with `NoValidHost`.
- After re-enabling scheduling and deleting `blocked`, the service was enabled and up. Both original instances were ACTIVE.
- Terraform replaced one instance. The new server had a different UUID, passed the Debian boot check and produced a clean follow-up plan.
- **Project 2 complete.** Terraform destroyed one resource. Only `first-vm` remained, still ACTIVE. Continue with [Project 3](03-ironic.md).
