# Operational state

**Resume at M01 — read-only physical host inventory.** No live deployment result has been recorded. Absence of evidence does not establish that the host is empty.

## Evidence available

[PR #1](https://github.com/labonsky/cloud-lab/pull/1) introduced the workbook, provisioning examples, acceptance checks and optional publisher. [Its validation run](https://github.com/labonsky/cloud-lab/actions/runs/50830981637) covered offline checks. The actual host, nested guests, service endpoints, backups and BookStack sync remain unverified.

| Milestone | Status | Missing evidence |
| --- | --- | --- |
| [M01](docs/01-foundation.md) | Unverified | Host inventory, rebuilt guest, KVM and second Ansible recap |
| [M02](docs/02-cloud.md) | Unverified | Tenant boot traced to a libvirt domain |
| [M03](docs/03-lifecycle.md) | Unverified | Three verified boots, clean plan and scheduling recovery |
| [M04](docs/04-release.md) | Unverified | Staged and promoted digest, boot and revert |
| [M05](docs/05-operations.md) | Unverified | Recovery, isolated restore and patch decision |
| [M06](docs/06-disconnected.md) | Unverified | Local pull and successful disconnected test cycle |

## Next action

On the intended physical Debian host, confirm the target locally. Run these read-only commands in the host session. Do not copy the raw output to GitHub.

```bash
hostnamectl
cat /etc/os-release
systemd-detect-virt || true
lscpu
lsblk -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINTS
ip -br link
ls -l /dev/kvm
cat /sys/module/kvm_amd/parameters/nested
```

Record missing paths as observations. Check CPU virtualization support, KVM availability, available disk space and which NIC carries management traffic. Compare with [M01](docs/01-foundation.md) before proposing changes. Never treat a CI runner, container or unrelated workstation as the physical host.

## Handover

- **Known blockers** — None demonstrated. Live validation requires access to the intended host.
- **Open decision** — Confirm the guest management subnet and isolated provider bridge against the real host inventory.
- **Recovery** — No live checkpoint recorded. Establish a clean guest checkpoint before deploying OpenStack.
- **Next evidence** — Put a sanitized inventory summary in M01. Keep M01 Unverified until the rebuild and acceptance checks pass.

Update this page in place when evidence changes. Put detailed results in the milestone completion record. Include the tested revision, any failure, what was restored and one concrete next action.
