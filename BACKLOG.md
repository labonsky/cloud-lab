# Prioritized work

Start with the first eligible item that lacks evidence in [STATE.md](STATE.md). If a check fails, reproduce the failure and recover the affected environment before promotion. Independent checks can continue.

| Priority | Work | Prerequisite | Exit evidence |
| --- | --- | --- | --- |
| P0 | [M01a · Inventory the host](STATE.md#next-action) | Confirm physical target | Private inventory and sanitized gaps |
| P0 | [M01b · Rebuild cloud01](docs/01-foundation.md) | M01a, network plan and recovery path | Accelerated guest and idempotent playbook |
| P0 | [M02 · Deploy reference cloud](docs/02-cloud.md) | M01 pass | VM console and domain trace |
| P0 | [M03 · Automate tenant tests](docs/03-lifecycle.md) | M02 pass | Repeated boot and scheduling recovery |
| P0 | [M04a · Stage Glance](docs/04-release.md) | M02 pass, isolated staging inputs | Authenticated API test for the candidate digest |
| P0 | [M04b · Promote and revert](docs/04-release.md) | M03 and M04a pass | Reference guest boots on candidate and restored release |
| P1 | [M05 · Rehearse incident and patch](docs/05-operations.md) | Known good release and restore inputs | Recovery record and patch decision |
| P1 | [M06 · Repeat disconnected](docs/06-disconnected.md) | Tested recovery, local dependencies and console access | Fresh pull, staged request, boot and rollback offline |

M03 and M04a can proceed independently. Optional follow-ups are second-compute migration, physical provisioning and a clean disconnected installation. Promote one only when a specific acceptance gap justifies it.
