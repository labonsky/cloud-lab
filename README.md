# cloud-lab

## TL;DR

- Use KVM and libvirt on one Debian 13 host.
- Start with [Project 1](docs/01-openstack.md). Create each VM only when needed.
- Run host commands in Bash from `~/projects/cloud-lab`.
- **All four projects complete.** The guides record verified results. Check existing resources before repeating any setup.

## Projects

1. [OpenStack](docs/01-openstack.md) — launch `first-vm` in Horizon and verify Debian boots in the console.
2. [Operations](docs/02-operations.md) — launch `debian13-test` with Terraform and verify scheduling after maintenance.
3. [Bare metal](docs/03-ironic.md) — provision Debian with Ironic, Redfish and PXE, verify SSH, then release the node.
4. [Kubernetes](docs/04-kubernetes.md) — verify a K3s API update, rollback and pod replacement behind one Service.

## Lab VMs

- `cloud01` — OpenStack via Kolla-Ansible, 12 vCPUs and 64 GiB RAM.
- `bm01` — simulated bare metal, 2 vCPUs and 4 GiB RAM.
- `k8s01` — K3s, 4 vCPUs and 16 GiB RAM.

## Park or restart the lab

- Clone [lifecycle-cloud-lab](https://github.com/labonsky/lifecycle-cloud-lab) beside this repository. Run as the regular libvirt user on the host.
- Stop [Basalt](https://labonsky.com/local-ai/inference-engines/basalt) before `start`. Keep all three VM definitions, including `bm01`, and leave the Redfish emulator running until `park`.
- Use `bash ~/projects/lifecycle-cloud-lab/lifecycle.sh status` to check the lab. Replace `status` with `park` to shut it down or `start` to bring it back.
- Both transitions finish with a PASS/WARN/FAIL report. Use `verify start` or `verify park` in place of `status` for a [read-only recheck](https://labonsky.com/infrastructure/cloud-lab/virtualization#verify-the-lab-state).
- Save work first. Disks and configuration stay in place. Leave the bare-metal target powered off and available in Ironic.

## Verify

- Find VM addresses in [host/lab.sh](host/lab.sh).
- Configure the [Horizon forward](docs/01-openstack.md#open-horizon) on the host. Open Horizon on the workstation.
- Record verified results on each project page. Keep secrets and raw output out of Git.
- Run `python3 -m unittest` after code changes.

## Later

- These optional archived exercises remain untested. Use the current [host script](host/lab.sh).
- [Run an OpenStack service on Kubernetes and release it through GitOps](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/4-glance.md), set up with [Ansible](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/k8s/setup.yml)
- [Backup and restore, a security patch, an OpenStack update and an offline release](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/5-operations.md). Practise the restore first.
