# Working in this repo

1. Read the status table in [README](README.md) and the page of the current milestone.
2. Know which machine you are on before running anything. Start with read-only commands.
3. Never touch anything outside the lab VMs, the `lab-mgmt` and `lab-provider` networks and `/var/lib/libvirt/images/cloud-lab`.
4. Keep credentials, real host details, raw logs and Terraform state in `private/` or out of the repo.
5. Say how to undo a change before making it. Keep changes small.
6. Run `python3 -m unittest`. Passing tests do not prove anything about the live lab, so never mark a milestone done from them.
7. Prefer deleting to adding. New tools and documents need a reason tied to a milestone.
