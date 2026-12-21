# cloud-lab

**[Start here — boot a Debian VM in Horizon](docs/01-openstack.md)**

Start with one KVM guest, `cloud01`, on a Debian 13 host. Kolla-Ansible installs OpenStack inside it. Nova runs the tenant VM using nested KVM. Glance stays with Kolla.

| Project | Proof it worked | Status |
| --- | --- | --- |
| [1. OpenStack](docs/01-openstack.md) | The Horizon console log shows a Debian boot | Not started |
| [2. Operations](docs/02-operations.md) | Terraform creates a second VM and scheduling recovers after maintenance | Not started |
| [3. Bare metal](docs/03-ironic.md) | Ironic provisions and releases a virtual server | Not started |
| [4. Kubernetes](docs/04-kubernetes.md) | A Python API rolls forward and back on an independent k3s VM | Not started |
| [5. Platform exercises](docs/05-platform.md) | Reproduce one failure and show recovery | Optional |

Create `bm01` only for project 3 and `k8s01` only for projects 4 and 5. The host manages two local libvirt networks. Management uses NAT and the provider network is isolated. No switch or router changes are required.

| Guest | Purpose | Management address | vCPU | RAM |
| --- | --- | --- | --- | --- |
| cloud01 | Kolla all-in-one | 10.77.0.11, VIP 10.77.0.20 | 12 | 64 GiB |
| bm01 | Redfish and PXE practice | DHCP on the provider network | 2 | 4 GiB |
| k8s01 | Standalone k3s | 10.77.0.12 | 4 | 16 GiB |

Record commands, issues and results on the relevant page. Keep secrets and raw output in the ignored `private/` directory. Run `python3 -m unittest` for offline checks. Live results are still pending.
