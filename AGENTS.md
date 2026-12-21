# Working in cloud-lab

## Start a session

1. Read [README](README.md), [project brief](PROJECT.md) and [operational state](STATE.md). Inspect the current branch, git status and recent commits. Preserve any work in progress.
2. Check [architecture](ARCHITECTURE.md), [decisions](DECISIONS.md), [backlog](BACKLOG.md) and the relevant [milestone](docs/00-roadmap.md). Follow the user's current goal. For a general request to continue, choose the highest-priority eligible task.
3. For host work, confirm whether the shell is on the physical host, a guest or an unrelated runner. Inspect private/inventory.yaml if available on the target. Start with read-only checks. Compare observations with recorded state and resolve discrepancies before changing anything.
4. If the host is unavailable, keep live claims unverified. Work on independent repository tasks and record any dependency that prevents the requested test.

## Execute and validate

- Keep Debian 13 as the local baseline. Preserve remote access, physical networking, NAS data and the existing documentation server. Avoid changing hostnames or enabling publication as a side effect.
- State the acceptance condition and rollback procedure before infrastructure changes. Prefer a small reproducible change with a regression test. Identify the affected target before destructive work.
- Use ignored private/ paths for real inventory and outputs. Never commit secrets, raw logs, tenant data, private endpoints or Terraform state. Do not copy credentials into prompts.
- Run `python3 -m unittest -q` and `python3 publish.py --check`. Run applicable live checks only on the correct target. Report any skipped tests. Never infer live success from mocked tests.

## Hand over

1. For a changed live result, update the milestone completion record and [STATE.md](STATE.md) together. Use Unverified for missing evidence, Blocked for a missing prerequisite, Fail for an observed mismatch and Pass for reproducible success. Include revision, outcome, recovery and remaining risk.
2. Update the next action and outstanding dependencies. Adjust [BACKLOG.md](BACKLOG.md) when priorities change. Record material decisions in decisions/ and [DECISIONS.md](DECISIONS.md). Avoid empty status edits for routine questions.
3. Use English, evidence-based milestones and no scheduling estimates. Keep the seven BookStack page titles and numeric prefixes stable. Root context files stay in Git.
4. Review the diff for private details, run the checks again after documentation edits and summarize what changed. For requested GitHub work, prepare a focused branch and PR with evidence and rollback instructions. Leave merging to the maintainer unless requested.
