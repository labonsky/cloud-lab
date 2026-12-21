# Working in cloud-lab

Read README.md and the relevant milestone before editing. Start with a read-only inventory for host tasks. Distinguish the physical host, the disposable cloud, Kubernetes staging and tenant VMs.

- State the acceptance condition and rollback procedure before infrastructure changes. Prefer a small reproducible change with a regression test.
- Keep Debian 13 as the local baseline. Preserve remote access, physical networking, NAS data and the existing documentation server. Avoid changing hostnames or enabling publication as a side effect.
- Store real inventory and outputs under ignored private/ paths. Never publish secrets, private addresses from real deployments, raw logs or state.
- Run python3 -m unittest -q and python3 publish.py --check. Document any missing live checks. Keep milestone status Unverified until supported by observed results.
- Update the relevant Markdown alongside code. Preserve the seven page titles and numeric prefixes. Use English and evidence-based milestones without scheduling estimates.
