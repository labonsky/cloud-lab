# cloud-lab

**[Start here: boot a Debian VM in Horizon](docs/01-openstack.md)**

A small OpenStack lab on one Debian 13 machine. OpenStack and Kubernetes run inside VMs that you can delete and rebuild.

| Project | Proof it worked | Status |
| --- | --- | --- |
| [1. OpenStack](docs/01-openstack.md) | The Horizon console log shows a Debian boot | Not started |
| [2. Operations](docs/02-operations.md) | Terraform creates a second VM and scheduling recovers after maintenance | Not started |
| [3. Bare metal](docs/03-ironic.md) | Ironic provisions and releases a virtual server | Not started |
| [4. Kubernetes](docs/04-kubernetes.md) | A Python API rolls forward and back on k3s | Not started |

Create each VM only when a project needs it.

| VM | Purpose | Address | vCPU | RAM |
| --- | --- | --- | --- | --- |
| cloud01 | OpenStack, installed by Kolla-Ansible | 10.77.0.11, API and Horizon on 10.77.0.20 | 12 | 64 GiB |
| bm01 | Pretends to be a physical server for Ironic | Given by OpenStack | 2 | 4 GiB |
| k8s01 | k3s | 10.77.0.12 | 4 | 16 GiB |

Write results on the project page. Keep secrets and raw output in the ignored `private/` folder. Check code changes with `python3 -m unittest`.

## Later

Start these once projects 1 to 4 have run. The guides were never tested, so expect to adjust them. Use the current `host/lab.sh`, not the old copy.

- [Run an OpenStack service on Kubernetes and release it through GitOps](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/4-glance.md), set up with [Ansible](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/k8s/setup.yml)
- [Backup and restore, a security patch, an OpenStack update and an offline release](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/5-operations.md). Practise the restore first.
