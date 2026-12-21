# ADR 0002 · Keep the handover in Git and infrastructure details local

**Status** — Accepted for the repository workflow.

## Context

An engineer or coding assistant may resume work without chat history. Public readers need reproducible evidence. Actual addresses, account names and raw logs can expose private infrastructure.

## Decision

Track the project brief, architecture, milestone status, backlog and decisions in Git. Link each status to a milestone completion record. Keep the machine-specific inventory under ignored private/ paths and credentials in their appropriate credential stores. Publish only reviewed numbered pages through the optional BookStack workflow.

## Alternatives and consequences

A chat transcript is difficult to audit and can become stale. A wiki-only handover would introduce an external dependency during isolation. Separate public and private records require a local inventory check at the start of host work. Revisit private storage if several operators need shared access.
