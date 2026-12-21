# 5 · Operations

**Goal:** show that you can run the platform when something goes wrong.

## Incident

Note the time, then take Glance away:

```bash
kubectl -n glance scale deploy/glance-api --replicas=0
```

Find out what a tenant notices. Does a running VM survive? Can a new VM boot from a cached image, and from a new one? Can Ironic deploy? Then recover with `--replicas=1` and prove it with both checks. Write the incident report below.

## Backup and restore

Images live on `k8s01` and their records on `cloud01`, so back up both machines together, switched off.

```bash
for vm in cloud01 k8s01; do virsh -c qemu:///system shutdown $vm; done
virsh -c qemu:///system list    # wait until both are gone
sudo mkdir -p /var/lib/libvirt/images/cloud-lab/backup
sudo cp --sparse=always /var/lib/libvirt/images/cloud-lab/{cloud01,k8s01}.qcow2 /var/lib/libvirt/images/cloud-lab/backup/
for vm in cloud01 k8s01; do virsh -c qemu:///system start $vm; done
```

Upload an image so you can see the restore undo it. Shut both VMs down, copy the backups over the originals, start them, and run both checks. Time it.

## Offline release

1. Build and push `r3` as in [milestone 4](4-glance.md), but do not apply it. `k8s01` has never seen this image.
2. Run `sudo host/lab.sh offline`. Confirm that `curl -m 5 https://debian.org` fails on both VMs.
3. Render and apply `r3`. The events from `kubectl -n glance describe pod` must show a pull from `10.77.0.12:5000`.
4. Run both checks with a new image and VM, then go back to `r1` and check again.
5. Run `sudo host/lab.sh online`.

This proves a release works without internet. It does not prove that you could install the cloud from nothing.

**Done when** the incident report is written, the restore is timed and the offline release passed.

## Incident report

- Impact, and who noticed:
- Timeline (started, detected, recovered):
- Cause:
- What worked and what slowed us down:
- Changes to make, with an owner:

## Result

- Date and commit:
- Restore time, and how much data was lost:
- What still needs the internet:
- What I learned:
