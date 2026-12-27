# cloud-lab

## TL;DR

- Use KVM and libvirt on one Debian 13 host.
- Start with [Project 1](docs/01-openstack.md). Create each VM only when needed.
- Run host commands in Bash from `~/projects/cloud-lab`.
- **Status** — host checks passed. `cloud01` booted with UEFI. OpenStack deployed. Compute registration and the first instance still need verification.

## Projects

1. [OpenStack](docs/01-openstack.md) — launch `first-vm` in Horizon and verify Debian boots in the console.
2. [Operations](docs/02-operations.md) — launch `debian13-test` with Terraform and verify scheduling after maintenance.
3. [Bare metal](docs/03-ironic.md) — use Ironic, Redfish and PXE to provision and release `bm01`.
4. [Kubernetes](docs/04-kubernetes.md) — deploy, update and roll back a Python API on K3s.

## Lab VMs

- `cloud01` — OpenStack via Kolla-Ansible, 12 vCPUs and 64 GiB RAM.
- `bm01` — simulated bare metal, 2 vCPUs and 4 GiB RAM.
- `k8s01` — K3s, 4 vCPUs and 16 GiB RAM.

## Verify

- Find VM addresses in [host/lab.sh](host/lab.sh).
- Open the [Horizon tunnel](docs/01-openstack.md#open-horizon) on your workstation.
- Record verified results on each project page. Keep secrets and raw output out of Git.
- Run `python3 -m unittest` after code changes.

## Later

- These archived exercises are untested. Finish the four projects first and use the current [host script](host/lab.sh).
- [Run an OpenStack service on Kubernetes and release it through GitOps](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/4-glance.md), set up with [Ansible](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/k8s/setup.yml)
- [Backup and restore, a security patch, an OpenStack update and an offline release](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/5-operations.md). Practise the restore first.
