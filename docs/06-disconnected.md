# 06 Operate without internet access

**Goal** — Demonstrate a release, tenant launch and rollback with no internet access.

**LLM task**

> Compare the dependency inventory with local registry and package logs. Find external references and propose a test that distinguishes an offline pull from a cache hit. Use only local inputs.

**Lead decision** — State which disconnected operations were proven, what still requires external access and who owns the next remediation.

1. On infra01 stage local Git, registry, DNS, NTP, verified guest image, pinned Terraform provider mirror and an internal signed Debian package mirror or snapshot. Include trixie, trixie-updates and trixie-security, plus required firmware components. Keep repository signature and expiry checks active. Record source, checksums, snapshot date and owner.
2. Inventory Kolla images, deployment venv dependencies, Ansible collections, Kubernetes system and CNI images, Flux resources and registry trust. Use an internal Git remote for Flux and internal endpoints for Kolla pulls. Stage a new tested Glance digest in the registry without pulling it onto cloud01. Keep the prior digest for rollback.
3. Keep console access. Disconnect the management network's NAT uplink for the disposable VMs only, retaining the same local addressing and isolated provider bridge. Verify no alternative IPv4 or IPv6 route, including via infra01. Confirm external HTTPS fails and local DNS, time and registry checks succeed. Do not change the home router, physical server access or NAS.
4. Pre-stage a separate disposable database and the 04 runtime configuration. Repeat 04 including the authenticated Kubernetes API check inside the isolated environment. Verify an internal registry pull by digest in logs, run 03 in a local management shell and revert to the prior digest. Record cached dependencies and failure points. Confirm no dependency on the external documentation server. Keep the local publishing toggle off.
5. Reconnect after recording the isolation window. Export only reviewed Markdown to the connected repository. When publishing is enabled, verify the existing BookStack page revision. Preserve a list of import approvals, access boundaries, restore evidence and outstanding risks.

**Pass** — A fresh local pull, tenant boot and rollback work disconnected. A clean installation from empty disks is a separate stretch exercise. This lab does not establish SecNumCloud qualification.

**Final handover** — Brief a colleague on the hardware boundary, the Kubernetes test, the Kolla release, an incident and a decision to defer work. Explain how you would remove one remaining external dependency.

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
