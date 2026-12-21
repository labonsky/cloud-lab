# ADR 0001 · Separate staging API validation from tenant boot verification

**Status** — Accepted for the lab design. Live validation is pending.

## Context

A Kubernetes Job can inspect the contents of a Glance image without starting the API. A running API can still fail when Nova requests a guest image. We need evidence for both failure modes.

## Decision

Use a Debian Kolla cloud as the reference environment. Deploy the candidate digest to an isolated Kubernetes namespace with its own image store and database. Require an authenticated image-list request before promoting the same digest to the reference cloud. Boot a fresh guest and verify its console marker. Record the previous working digest and repeat the boot after rollback.

## Alternatives and consequences

A Kolla-only lab leaves Kubernetes service packaging untested. Moving the entire control plane to Kubernetes at the outset adds identity, messaging, storage and migration dependencies to the first compute exercise.

The split design has two configuration paths. A passing boot cannot prove that Nova used the staging endpoint. Neither environment demonstrates physical high availability. Revisit this decision when the acceptance test requires Nova to use the Kubernetes-hosted API directly.
