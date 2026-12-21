# 05 Run an on-call and upgrade drill

**Goal** — Recover Glance on the disposable Debian cloud and decide whether a service update is safe.

**LLM task**

> Use sanitized incident observations to rank causes. For each, provide one discriminating check. Draft a postmortem that separates facts from hypotheses and flags any schema change that limits rollback.

**Lead decision** — Arbitrate between a feature release and a patch. Name the impact, recovery owner and evidence required to resume.

1. From infra01 run a recurring scoped image-list check. Keep timestamps, latency and result only. Alert locally on two consecutive failures. Define recovery as two successes and a verified new guest.
2. Save the running image and configuration. Verify console access to cloud01. During the controlled drill, stop only the lab Glance API container using its verified name. Prepare the matching start command first. If automation immediately restarts it, record that behavior. Observe an image lookup failure and check the existing guest. Restore the API even if a test fails. Check service health and run 03 with a fresh guest.
3. Record detection delay, tenant impact, recovery time, root cause, follow-up owner and escalation criteria. Record the feature decision affected by this incident.
4. Separately rehearse an update within 2026.1. Read the [Kolla operations guide](https://docs.openstack.org/kolla-ansible/2026.1/user/operating-kolla.html). Save configuration, passwords, database and image data privately. Take a consistent powered-off checkpoint of all cloud01 disks. Restore a copy on an isolated network with no address conflicts and verify a boot before proceeding.
5. Pin the updated Kolla revision and compatible Debian image set. Check migrations and prechecks before redeployment. Verify compute registration, tenant networking and 03. If the schema changed, use the tested coordinated restore or documented forward recovery. Reverting an image alone cannot undo a database migration.

**Pass** — Provide an incident report, verified restore, before/after versions and a release decision. A patch rehearsal covers fewer changes than a full series upgrade. Never interrupt the NAS, VPS or physical management access.

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
