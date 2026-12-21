# 00 OPCP homelab roadmap

**Target** — Operate one repeatable Debian 13 cloud. Release a Glance image, prove tenant VMs still boot, recover from a failed update and repeat the release without internet access. Connect the evidence with a Git revision and image digest.

## Milestones

| Page | Outcome | Evidence required to pass |
| --- | --- | --- |
| 01 | Rebuild cloud01 | Recreated guest exposes nested KVM. Second Ansible run reports zero changes and failures. |
| 02 | Trace a real tenant boot | Match the Nova UUID to the accelerated libvirt domain, verify network assignment and Debian console output. |
| 03 | Automate the regression test | Three verified boots, clean Terraform plan and recovery after compute scheduling is restored. |
| 04 | Ship a Glance change | Build a Debian service image, verify its digest and authenticated Kubernetes API, promote the same digest to Kolla, boot a new VM and verify rollback. |
| 05 | Make a patch decision | Demonstrate detection, service recovery, an isolated restore and before/after patch tests. Record a go or no-go decision. |
| 06 | Demonstrate disconnected operation | Confirm external access is blocked. Prove an uncached internal pull, authenticated API response, fresh tenant boot and rollback. |

**Start at 01.** After 02, work on 03 and the image build and Kubernetes checks in 04 independently. Combine both results before promoting a release. Continue to 05 and 06 only with a known good rollback target. Optional exercises never block the main path.

## How to work with the LLM

1. Give the agent the current page and sanitized observations. Request a failing test or failure condition, a minimal change and a rollback procedure. Use the page-specific prompt below the goal.
2. Review the diff, execute it in the disposable lab and collect the actual result. An agent's explanation is a hypothesis until verified. Keep raw logs, credentials and Terraform state outside published material.
3. Mark **Pass** only when all checks are reproducible. Mark **Fail** for an observed mismatch, **Blocked** for an unmet dependency or **Unverified** if no live evidence exists. On failure, isolate the cause, change one thing and repeat the same check. Keep infrastructure changes separate from documentation publishing.
4. Save the result in that page's completion record. Review the Markdown diff before merging. Existing BookStack automation publishes only when enabled. Use a local model and local Git during isolation.

## Release decision

Core owns the image, compatibility tests and service recovery. Platform supplies Kubernetes, networking and shared dependencies. If a patch conflicts with a feature, compare tenant impact, advisory applicability and recovery risk. Name the owner, describe what you defer and state what evidence would change the decision. Explain the decision in English to someone who must operate the service.

**Evidence boundary** — Kubernetes serves the staging API. The reference cloud uses Kolla's own endpoint. Only an authenticated request to the staging endpoint proves that service works. Only a separate tenant test demonstrates the reference cloud can launch a VM. These tests do not establish that Nova uses the Kubernetes endpoint.

## Physical layout


| Location | Role | Initial allocation |
| --- | --- | --- |
| Physical host | Debian 13, KVM, libvirt and local AI | Size for the guests below plus host overhead |
| cloud01 on main host | Single-node Kolla, nested KVM | 12 vCPU, 64 GiB, 400 GiB |
| k8s01 on main host | kubeadm, containerd, Flux | 6 vCPU, 24 GiB, 150 GiB, add in 04 |
| infra01 on main host | Local registry, Git, DNS, NTP, mirrors | 4 vCPU, 8 GiB, 200 GiB, add in 04 |
| compute02 on main host | Optional migration practice | 8 vCPU, 32 GiB, 250 GiB |
| External backup storage | Debian 13 target, dedicated backup share only | Outside the failure drills |
| External documentation server | Existing BookStack HTTPS API | No server work |

The three core VMs total 22 vCPUs, 96 GiB and 750 GiB. CPU time is shared. Check actual disk headroom before snapshots. No high availability is implied.
