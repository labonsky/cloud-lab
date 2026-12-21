# cloud-lab

A small OpenStack cloud on one Debian 13 machine. It is built to practise running the platform: provisioning bare metal, releasing a service, breaking it, recovering it, and doing all of that without internet.

```mermaid
flowchart LR
    subgraph host["Physical host · Debian 13 · KVM"]
        subgraph cloud01["cloud01 · OpenStack (Kolla)"]
            nova["Nova"]
            ironic["Ironic"]
        end
        subgraph k8s01["k8s01 · Kubernetes (k3s)"]
            glance["Glance"]
            registry["Registry"]
        end
        bm01["bm01 · virtual bare-metal node"]
    end
    registry -->|image digest| glance
    glance -->|guest images| nova
    glance -->|guest images| ironic
    nova --> vm["Tenant VM"]
    ironic -->|Redfish and PXE| bm01
```

## Status

**Next step: milestone 1, run `host/lab.sh check` on the physical host.**

| # | Milestone | Done when | Status |
| --- | --- | --- | --- |
| 1 | [Host](docs/1-host.md) | `cloud01` can be deleted and rebuilt with one command | Not started |
| 2 | [OpenStack](docs/2-openstack.md) | Terraform boots a VM and the boot check passes | Not started |
| 3 | [Bare metal](docs/3-bare-metal.md) | Ironic takes `bm01` from enrolled to active | Not started |
| 4 | [Glance on Kubernetes](docs/4-glance.md) | Nova boots from it, and a release is rolled back | Not started |
| 5 | [Operations](docs/5-operations.md) | An incident, a restore and an offline release are written up | Not started |

Nothing here has run on real hardware yet. Only the offline checks below have passed. Change a status only after seeing the result on the lab, and fill in the Result section of that page.

## Machines

| Name | Address | vCPU | Memory | Disk |
| --- | --- | --- | --- | --- |
| cloud01 | 10.77.0.11, API on 10.77.0.20 | 12 | 64 GiB | 300 GB |
| k8s01 | 10.77.0.12 | 4 | 16 GiB | 100 GB |
| bm01 | 10.78.0.x, given by Neutron | 2 | 4 GiB | 20 GB |

## Layout

| Path | Contents |
| --- | --- |
| `host/` | Script and definitions that build the VMs |
| `kolla/` | OpenStack settings, one file per milestone |
| `k8s/` | Glance on Kubernetes |
| `tenant/` | Terraform for a test VM |
| `checks/` | Live checks for a booted VM and for Glance |
| `docs/` | Steps and results for each milestone |
| `private/` | Credentials and generated config. Ignored by Git. |

Design choices are in [decisions.md](decisions.md).

## Offline checks

```bash
python3 -m unittest
```
