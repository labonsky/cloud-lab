# Project brief

**Cloud Lab** is an independent Debian 13 homelab for practicing OpenStack service ownership and compute operations. The central release question is whether a change to Glance, the image service, can survive staging, tenant provisioning, rollback and loss of internet access.

## What success looks like

- Trace a guest from the Nova API through scheduling and networking to a KVM domain.
- Build a Debian Glance image and prove the same digest works at the staging API and in the reference cloud.
- Automate repeatable tenant boots, recover from a service failure and demonstrate an isolated restore.
- Repeat a release with a fresh internal image pull while external connectivity is blocked.
- Hand another engineer a reproducible procedure, evidence, an escalation owner and a reasoned release decision.

The [six milestone pages](docs/00-roadmap.md) define the acceptance tests. [STATE.md](STATE.md) records progress. [BACKLOG.md](BACKLOG.md) orders the work.

## Operating constraints

Use Debian 13 for local Linux hosts and guests. Keep physical networking, remote access, existing storage and the external documentation server outside failure drills. Exercise destructive changes only on identified disposable resources with a recovery path. Keep the optional [terminal bootstrap](https://github.com/labonsky/labonsky-bootstrap) independent of cloud provisioning.

Use Git for reviewed engineering documents. BookStack may mirror the seven numbered pages when explicitly enabled. Keep private operational context local. The lab demonstrates individual exercises on a shared failure domain. It makes no production, certification or availability claim.

## Engineering practice

Write acceptance conditions first. Have the assistant propose a failing case and a minimal change. Review the diff, run the test and document observed evidence. Explain trade-offs in English, including what was deferred and what would change the decision. Clearly label simulated coaching or incident scenarios.
