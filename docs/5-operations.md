# 5 · Operations

**Goal:** show that you can keep the platform current and recover it when something goes wrong. Do the backup first, because the other exercises rely on it.

## Backup and restore

Images live on `k8s01` and their records on `cloud01`, so back up both machines together, switched off.

```bash
dir=/var/lib/libvirt/images/cloud-lab
for vm in cloud01 k8s01; do virsh -c qemu:///system shutdown $vm; done
virsh -c qemu:///system list    # wait until both are gone
sudo mkdir -p $dir/backup
sudo cp --sparse=always $dir/cloud01.qcow2 $dir/k8s01.qcow2 $dir/backup/
for vm in cloud01 k8s01; do virsh -c qemu:///system start $vm; done
```

Upload an image so you can see the restore undo it. Shut both VMs down, copy the backups over the originals and start them. Run `checks/glance.py --all` and the boot check. Time it.

## Incident

Note the time, then take Glance away. Flux would repair it, so pause Flux first.

```bash
flux suspend kustomization glance
kubectl -n glance scale deploy/glance-api --replicas=0
```

Find out what a tenant notices. Does a running VM survive? Can a new VM boot from a cached image, and from a new one? Can Ironic deploy? Then run `flux resume kustomization glance`, prove recovery with both checks, and write the incident report below.

## Security patch

1. List the Python packages in the running image and look for known vulnerabilities in the [OpenStack advisories](https://security.openstack.org/ossalist.html) and [OSV](https://osv.dev):

   ```bash
   kubectl -n glance exec deploy/glance-api -- /var/lib/kolla/venv/bin/pip list
   ```

2. Pick one that applies. Check that the fixed version is compatible with OpenStack 2026.1. If nothing applies, write that down and practise with a harmless minor update.
3. Fill in the decision below **before** releasing.
4. Release it: `k8s/release.sh r3 PACKAGE==VERSION`, promote, confirm the new version with `pip list`, and run both checks.

`release.sh` installs exactly the package you name, without its dependencies. Repeat the patch in later releases until Kolla's own image contains the fix.

## OpenStack update

Update within 2026.1. Take a fresh backup, read the [release notes](https://docs.openstack.org/releasenotes/kolla-ansible/2026.1.html) and fill in a decision first. On `cloud01`:

```bash
source ~/kolla/bin/activate && cd ~
cp -r /etc/kolla ~/kolla-config-before
sudo docker ps --format '{{.Names}} {{.Image}}' > ~/images-before.txt
pip install --upgrade git+https://opendev.org/openstack/kolla-ansible@stable/2026.1
kolla-ansible install-deps
kolla-ansible pull -i all-in-one
kolla-ansible prechecks -i all-in-one
kolla-ansible deploy -i all-in-one
sudo systemctl disable --now kolla-glance_api-container.service
```

This may also have migrated the Glance database, while Kubernetes still runs the old Glance. Build and promote `r4` straight away so both match again. Then check Nova, Ironic and Glance.

An image rollback does not undo a database migration. If the update fails after a migration, go back with the backup, not with `git revert`.

Moving to the next OpenStack series is a separate exercise. It uses `kolla-ansible upgrade` and Kolla's own [upgrade guide](https://docs.openstack.org/kolla-ansible/latest/user/operating-kolla.html).

## Offline release

1. While online, build `r5` but do not promote it: `k8s/release.sh r5`
2. Confirm `k8s01` does not have it yet. This must print nothing:

   ```bash
   digest=$(awk '$1 == "r5" {print $2}' private/releases.txt | cut -d@ -f2)
   ssh lab@10.77.0.12 sudo k3s crictl images --digests --no-trunc | grep "$digest"
   ```

3. Run `sudo host/lab.sh offline`. Confirm that `curl -m 5 https://debian.org` fails on both VMs.
4. Promote `r5`, then collect three pieces of evidence:

   ```bash
   kubectl -n glance get events | grep -i pull
   kubectl -n glance get pods -o jsonpath='{.items[*].status.containerStatuses[*].imageID}'    # must end in $digest
   ssh lab@10.77.0.12 "sudo journalctl -u docker-registry --since -10min | grep $digest"
   ```

5. Upload a new image, boot a VM from it and run both checks.
6. Revert through Git as in milestone 4 and check again. Then run `sudo host/lab.sh online`.

This proves a release works without internet. It does not prove that you could install the cloud from nothing.

**Done when** the restore is timed, the incident report is written, one patch and one update each have a decision, and the offline release has all its evidence.

## Decision (one for the patch, one for the update)

- What is affected, and how badly:
- Go or no-go, and why:
- What waits because of this:
- How we would go back, and when that stops being possible:
- Who owns the follow-up:

## Incident report

- Impact, and who noticed:
- Timeline (started, detected, recovered):
- Cause:
- What worked and what slowed us down:
- Changes to make, with an owner:

## Result

- Date and commit:
- Restore time, and how much data was lost:
- Versions before and after:
- What still needs the internet:
- What I learned:
