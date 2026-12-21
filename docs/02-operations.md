# 2 · Operate the cloud

Use Terraform to boot a second VM on the same network. Then watch what happens when the only compute node stops accepting new work.

## Boot and verify

Install [Terraform](https://developer.hashicorp.com/terraform/install) on the host. From the repository root in Bash, load the CLI profile in each new session.

```bash
source .venv/bin/activate
export OS_CLIENT_CONFIG_FILE="$PWD/private/clouds.yaml" OS_CLOUD=kolla-admin
terraform -chdir=tenant init
terraform -chdir=tenant apply
server=$(terraform -chdir=tenant output -raw server_id)
python3 tenant/boot.py "$server"
```

[Terraform](../tenant/main.tf) passes cloud-init instructions on a config drive. Nova reports `ACTIVE` before Debian finishes booting. The check waits for `LAB_DEBIAN_READY` in the console. If it fails, run `openstack console log show debian13-test`.

To check acceleration, inspect the domain for that exact server. Expect `type='kvm'`.

```bash
ssh lab@10.77.0.11 sudo docker exec nova_libvirt virsh dumpxml "$server" | grep '<domain type'
```

## Pause scheduling

List the compute hosts. Use the actual host name in both `service set` commands if it differs from `cloud01`.

```bash
openstack compute service list --service nova-compute
openstack compute service set --disable --disable-reason maintenance cloud01 nova-compute
openstack server create blocked --flavor lab.small --image debian-13 --network first-net --wait
```

Expect the last command to fail. Check the fault and the existing VM, then **re-enable scheduling** even if the failure looks different.

```bash
openstack server show blocked -c status -c fault
openstack server list
openstack compute service set --enable cloud01 nova-compute
openstack server delete blocked --wait
```

## Prove recovery

```bash
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab
python3 tenant/boot.py "$(terraform -chdir=tenant output -raw server_id)"
terraform -chdir=tenant plan
```

Record the fault, whether the existing VM stayed up, and the new boot result. Expect a clean plan. Remove just the Terraform VM with `terraform -chdir=tenant destroy`.

**Observed result** — pending.
