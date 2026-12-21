# cloud-lab

Can a new OpenStack Glance image serve authenticated requests, boot a Debian tenant VM and roll back cleanly with internet access disabled?

This repository turns that question into six reproducible exercises. It includes a Debian 13 host baseline, a Kolla Ansible example, Terraform tenant resources, a Kubernetes staging template and Python acceptance checks.

**Resume work** — Start with [STATE.md](STATE.md) for verified progress, blockers and the next action. Use [BACKLOG.md](BACKLOG.md) to choose work and [AGENTS.md](AGENTS.md) to start a fresh coding session.

[Project brief](PROJECT.md) · [Architecture and ownership](ARCHITECTURE.md) · [Decision index](DECISIONS.md)

## Architecture

```mermaid
flowchart TD
    host["Debian 13 host • KVM"] --> cloud["cloud01 • Kolla OpenStack"]
    host --> stage["k8s01 • Kubernetes staging"]
    host --> infra["infra01 • Git and registry"]
    infra -->|Glance digest| stage
    infra -->|Approved digest| cloud
    stage --> api["Authenticated image list"]
    cloud --> guest["Debian tenant VM"]
    guest --> boot["Console boot marker"]
```

The staging API and the reference cloud have separate endpoints. A successful staging check establishes that the candidate responds. A fresh tenant boot verifies the reference deployment after promotion. [Why use two environments?](decisions/0001-release-boundary.md)

## Start here

Use Python 3.11 or newer from the repository root. These checks require no cloud credentials.

```bash
python3 -m unittest -q
python3 publish.py --check
```

Read the [roadmap](docs/00-roadmap.md), then begin with a read-only host inventory. Keep your machine's actual hostname in private inventory. The optional [terminal bootstrap](https://github.com/labonsky/labonsky-bootstrap) is a separate project.

For host work, create a private reference once from the [blank inventory](examples/inventory.example.yaml). Keep the file local. M01 uses a separate Ansible inventory at `private/hosts.ini`.

```bash
mkdir -p private
cp -n examples/inventory.example.yaml private/inventory.yaml
git check-ignore private/inventory.yaml
```

| Milestone | Evidence required |
| --- | --- |
| [01 · Compute foundation](docs/01-foundation.md) | Rebuild a nested KVM guest and show a clean second Ansible run |
| [02 · Reference cloud](docs/02-cloud.md) | Connect the Nova UUID to the libvirt domain and console output |
| [03 · Tenant automation](docs/03-lifecycle.md) | Verify three boots, Terraform convergence and maintenance recovery |
| [04 · Glance release](docs/04-release.md) | Demonstrate an authenticated staging request, promotion and rollback |
| [05 · Operations](docs/05-operations.md) | Recover a service, restore an isolated copy and evaluate a patch |
| [06 · Disconnected operation](docs/06-disconnected.md) | Prove a fresh internal image pull, tenant boot and rollback without internet |

## Working agreements

- [Contribution guide](CONTRIBUTING.md) covers review and evidence. [Agent instructions](AGENTS.md) apply to coding assistants.
- The [image check](gitops/check.yaml) and [staging deployment](stage/glance.yaml) require separate Flux paths. Replace placeholders and prepare staging dependencies before applying either.
- GitHub Actions runs offline checks. [BookStack publication](BOOKSTACK.md) is disabled by default. No workflow provisions lab infrastructure.
- Use only disposable test resources. The single physical host is one failure domain. Keep actual inventory, credentials, tenant data, plans, state and raw logs outside Git.
