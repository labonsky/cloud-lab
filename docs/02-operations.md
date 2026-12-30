# 2 · Operate the cloud

Test scheduling during maintenance.

## Boot and verify

- Install [Terraform](https://developer.hashicorp.com/terraform/install) on the host.
- Enter `bash` from Fish. Load the CLI profile in each session. Stop on errors unless a failure is expected.

```bash
cd ~/projects/cloud-lab && source .venv/bin/activate &&
  export OS_CLIENT_CONFIG_FILE="$PWD/private/clouds.yaml" OS_CLOUD=kolla-admin &&
  openstack server list
```

- Boot `debian13-test` with [Terraform](../tenant/main.tf).

```bash
terraform -chdir=tenant init &&
  terraform -chdir=tenant validate &&
  terraform -chdir=tenant plan
```

- For the first deployment, expect one instance to add and no changes or deletions. Stop if the plan differs.

```bash
terraform -chdir=tenant apply &&
  server=$(terraform -chdir=tenant output -raw server_id) &&
  python3 tenant/boot.py "$server"
```

- Nova may report `ACTIVE` early. The [check](../tenant/boot.py) waits for `LAB_DEBIAN_READY` from cloud-init.
- On failure, compare `terraform -chdir=tenant state list` and `openstack server list`. Check the fault by ID for an ERROR server or `openstack console log show SERVER_ID` for a missing marker. Restore scheduling before retrying. If state tracks the failed instance, follow [replacement](#prove-recovery). Otherwise resolve any orphan by ID before repeating the plan.
- Check the server’s domain for `type='kvm'`.

```bash
ssh lab@10.77.0.11 sudo docker exec nova_libvirt virsh dumpxml "$server" | grep '<domain type'
```

## Pause scheduling

- Require the regular compute service on `cloud01` to be enabled and up. Ironic can add another service after Project 3. Stop if a server named `blocked` already exists.

```bash
openstack compute service list --service nova-compute
openstack server list --name '^blocked$'
```

- This temporarily prevents new VM scheduling. Expect the request for `blocked` to fail. The subshell restores scheduling on exit.

```bash
(
  openstack compute service set --disable --disable-reason maintenance cloud01 nova-compute || exit 1
  trap 'openstack compute service set --enable cloud01 nova-compute || echo "Re-enable scheduling manually" >&2' EXIT
  timeout 300s openstack server create blocked --flavor lab.small --image debian-13 \
    --network first-net --wait -f value -c id
)
```

- Check the fault and existing VMs. A local timeout does not cancel the request. Confirm scheduling recovered.

```bash
openstack server show blocked -c status -c fault
openstack server list
openstack compute service list --service nova-compute
```

- **If still disabled after interruption**, re-enable scheduling and verify again.

```bash
openstack compute service set --enable cloud01 nova-compute
```

- Remove only this run’s confirmed test server with `timeout 300s openstack server delete SERVER_ID --wait`. Recheck the list after a timeout.

## Prove recovery

- Replace the Terraform VM and verify the new boot.

```bash
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab &&
  server=$(terraform -chdir=tenant output -raw server_id) &&
  python3 tenant/boot.py "$server" &&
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
- **30 December 2026** — Using separate state, Terraform 1.17.3 and OpenStack provider 3.6.0 created, replaced and destroyed the test instance. Both boots used KVM and printed `LAB_DEBIAN_READY`.
- Replacement changed the server and port IDs. The follow-up plans showed no changes. Destroy restored the original server and port inventory.
