# Architecture and ownership

**Current evidence** — The repository contains templates, offline checks and runbooks. See [STATE.md](STATE.md) for what has actually been observed. The diagram describes the target release path.

```mermaid
flowchart TD
    build["Glance source and Debian base"] --> registry["infra01 • registry"]
    registry --> stage["k8s01 • staging API"]
    stage --> check{"Authenticated image list passes?"}
    check -->|No| hold["Hold promotion and diagnose"]
    check -->|Yes| promote["Promote tested digest"]
    registry -->|Same digest| cloud["cloud01 • Kolla Glance"]
    promote --> cloud
    cloud --> nova["Nova and nested KVM"]
    nova --> guest["Debian tenant console marker"]
```

| Boundary | Responsibility | Proof |
| --- | --- | --- |
| Physical Debian host | KVM, libvirt and isolated guest networking | Nested acceleration and management connectivity |
| Platform services | Kubernetes, registry trust, identity access and staging dependencies | Running dependencies and a reachable private endpoint |
| Service owner | Build, test and promote Glance | Revision, digest, authenticated response and rollback |
| Compute owner | Scheduling, ports and guest lifecycle | UUID, accelerated domain and boot marker |
| Connected documentation runner | Optional Git to BookStack publication | Reviewed diff and zero-change preview after publishing |

## Deployment map

Use the [roadmap allocation table](docs/00-roadmap.md#physical-layout) for sizing. The physical machine hosts all three lab VMs. The Kubernetes deployment and reference cloud use different Glance endpoints. The tenant runs inside cloud01. The optional second compute adds scheduling practice but shares the same physical failure domain.

- [Image Job](gitops/check.yaml) inspects package metadata. [Staging Deployment](stage/glance.yaml) requires private configuration and an isolated store and database. [API check](lab/check_stage.py) exercises the forwarded endpoint.
- [Tenant resources](tenant/main.tf) exercise the Kolla cloud. [Boot check](lab/boot.py) requires a Debian console marker in addition to ACTIVE.
- [Disconnected operation](docs/06-disconnected.md) keeps internal Git, registry, DNS and time available. Disconnect only disposable VM uplinks. Keep host remote access and the external documentation server untouched.

See [ADR 0001](decisions/0001-release-boundary.md) for why the two tests stay separate.
