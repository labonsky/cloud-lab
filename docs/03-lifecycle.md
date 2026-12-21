# 03 Automate the tenant lifecycle

**Goal** — Reuse one test for every subsequent release. On a Debian management node with Terraform, the OpenStack CLI and a scoped member profile, export OS_CLOUD and OS_CLIENT_CONFIG_FILE for that profile. Confirm the selected project is disposable. Choose the verified Debian 13 image with cloud-init and a serial console. Use at least 2 GiB RAM and adequate root disk. Check the example subnet for conflicts.

**LLM task**

> Review tenant/main.tf and lab/boot.py. Add a negative test for ACTIVE without the Debian console marker. Show the failure that the test prevents and review the proposed destroy plan for resources outside the lab.

**Lead decision** — Choose which checks must block a release and explain how to distinguish a broken test from a failed guest.

```bash
cd tenant
export TF_VAR_image_id="$IMAGE_ID"
export TF_VAR_flavor_id="$FLAVOR_ID"
terraform init
terraform validate
terraform plan -out=launch.tfplan
terraform apply launch.tfplan
terraform plan -detailed-exitcode
python3 ../lab/boot.py "$(terraform output -raw server_id)"
```

The example creates a network, subnet, restricted security group, port and server. The guest emits a marker only after checking Debian version 13. The Python check waits for both ACTIVE and that console line. It needs console-log permissions and functioning cloud-init metadata. If the default private network lacks metadata, verify Neutron metadata delivery or configure a supported config drive. Keep state and plans private. Commit the provider lock file.

1. Check for exit code 0 on the second plan. Review terraform plan -destroy before destroying only these test resources. Repeat three launches.
2. In a separate administrative session disable scheduling on the sole nova-compute service. Confirm the current guest remains up while a separate disposable launch cannot schedule. Always re-enable scheduling, clear the failed request and retry.
3. Optionally add compute02 with Debian 13, compatible CPU exposure and equivalent networks using a Kolla multinode inventory. Test a supported migration path before claiming migration experience.

**Pass** — Three verified boots, a clean plan and successful recovery from maintenance. Explain how a scheduling failure differs from a host failure.

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
