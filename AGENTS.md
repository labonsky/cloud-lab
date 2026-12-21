# Working in this repo

The goal is to run the lab and learn from it, not to improve the repo.

## Scope

- Do only what was asked. Mention other ideas in one line and don't build them.
- Change the repo only to fix something that failed on the real lab, or when asked.
- Don't add files, scripts, dependencies, CI jobs, security checks or abstractions unless asked. Edit what exists.
- Fix a problem with the smallest change that works. Prefer deleting to adding.
- Add a test only for a bug that really happened.
- If asked for a review, report only problems that would break a run or lose data. "Nothing to fix" is a good answer.

## Safety

- Check which machine you are on. Touch only the lab host and its lab VMs, never the NAS, router, switch or VPS.
- Say how to undo a change before making it.
- Don't weaken the checks in `host/lab.sh` that protect other VMs and disks.
- Keep passwords, raw logs and Terraform state out of Git.

## Work

- Follow the current project in the [README](README.md), one at a time.
- Run `python3 -m unittest` after changing code.
- Write down only results you saw on the lab. Passing tests don't count.
