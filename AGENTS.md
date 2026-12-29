# Working in this repo

The goal is to learn by deploying, operating and troubleshooting a working cloud. Repository improvements are secondary.

## Scope

- Do only what was asked. Mention other ideas in one line and don't build them.
- Change the repo only when asked, when something fails on the lab, or when a confirmed bug (reproduced, not suspected) would prevent deployment.
- Don't add files, scripts, dependencies, CI jobs, security checks or abstractions unless asked. Edit what exists.
- Prefer existing tools and built-in features over custom code. Keep the learning exercises hands-on.
- Fix a problem with the smallest change that works. Prefer deleting to adding.
- Add a test only for a bug that really happened.
- If asked for a review, report only functional bugs, data-loss risks and incorrect instructions. "Nothing to fix" is a good answer.

## Documentation

- Keep lab guides short. Prefer bullets with one action or point per bullet.
- Use copyable command blocks. Keep essential checks and rollback steps. Cut repetition.

## Safety

- Check which machine you are on. Touch only the lab host and its lab VMs, never the NAS, router, switch or VPS.
- Say how to undo a change before making it.
- Don't weaken the checks in `host/lab.sh` that protect other VMs and disks.
- Keep passwords, raw logs and Terraform state out of Git.

## Work

- All four [projects](README.md) are complete. Maintain the existing lab. For a requested exercise, follow the relevant guide one project at a time.
- Run `python3 -m unittest` after changing code.
- Write down only results you saw on the lab. Passing tests don't count.
