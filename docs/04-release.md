# 04 Ship a Glance image through GitOps

**Goal** — Test a Debian Glance API image on Kubernetes and release it through Kolla. Keep the two environments independent.

**LLM task**

> Compare the Dockerfile, image Job and serving Deployment. Trace one immutable digest. Propose a negative API test, a change for the selected package advisory and a rollback diff. Identify all inputs Platform must supply.

**Lead decision** — Decide whether the image can be promoted. A package version check, TCP readiness or a label-only change does not demonstrate a working patched API.

1. Add Debian 13 infra01 and k8s01 using 01 with unique management IPs, SSH keys and hostnames. On infra01 provide a private Git repository and a TLS registry. Install its CA in Docker on the build node and cloud01, and in containerd on k8s01. Configure pull access separately. Keep registry credentials out of Git.
2. On k8s01 follow the [kubeadm guide](https://kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/) using a supported pinned minor, containerd with systemd cgroups and a matching CNI. For one-node scheduling allow workloads on the control plane. Verify Ready and working DNS. Create namespace image-tests. Configure a pull secret if needed. Install [Flux](https://fluxcd.io/flux/get-started/) against local Git. Point its reconciliation at ./gitops after replacing the example image. Keep publishing CI on the connected side.
3. On cloud01 record the running glance_api image, digest and existing Kolla settings. On a Debian build node use that exact Debian Glance API digest as BASE. Set TARGET to a unique registry tag for this revision. Build from the repository root.

```bash
docker build --build-arg BASE="$BASE" --build-arg REVISION="$(git rev-parse HEAD)" -t "$TARGET" -f lab/Dockerfile lab
docker push "$TARGET"
```

4. Record the pushed digest. Replace the placeholder in gitops/check.yaml with the registry path at that digest, update the Job name on every revision and commit. Verify Flux reconciliation and inspect the Job. The test bypasses Kolla startup to check the OS and Glance package metadata. It does not serve API requests.

```bash
kubectl -n image-tests wait --for=condition=complete job/glance-check-r001 --timeout=210s
kubectl -n image-tests logs job/glance-check-r001
```

## Run a serving API on Kubernetes

Collect baseline boot evidence in 03 independently while preparing staging. Keep the Job in gitops/ separate from the serving Deployment in stage/. The Job only checks the installed package. The following exercise requires a configured test environment. Use the same digest in both paths.

**Platform handoff** — Request a namespace, registry access, a network policy allowing only required dependencies, trusted internal CA, working DNS, and a dedicated empty staging database with a restricted database account. Provision a separate Glance service user in the lab Keystone and a test project. Supply isolated messaging and cache endpoints if enabled. Keep the reference service catalog unchanged. Ensure the cluster can reach Keystone and database endpoints. Do not mount production configuration or point staging at the reference Glance database.

**Core handoff** — Inspect the rendered config.json and startup command for the exact Kolla image on cloud01. Reproduce its file layout privately under private/glance-stage/ using only staging credentials and endpoints. Include the service config, paste pipeline, WSGI configuration, CA files and all sources specified by config.json. The sample Secret mount assumes flat files. Adapt the mount for subdirectories if required. Configure the image's supported HTTP server on 0.0.0.0 port 9292 inside the isolated test network, with Keystone authentication and a disposable filesystem store. Check application UID and writable log and data paths. Run the release's glance-manage db_sync once against the staging database using the same service config before starting the API. Confirm the database target first. Keep secrets out of Git and logs.

1. With the lab context selected, create the runtime Secret below. Set the image in stage/glance.yaml to the tested digest. Review the rendered resources and the service account. Configure a second Flux Kustomization for ./stage with health checks and wait for reconciliation.
2. Run the port-forward and use another terminal with a scoped lab member profile to run the check. It uses Keystone for authentication and sends the token only to the local forward. Confirm the forward targets the expected lab service before running it.

```bash
kubectl config current-context
kubectl -n image-tests create secret generic glance-stage-v1 --from-file=private/glance-stage/
kubectl kustomize stage
# After Flux has deployed the reviewed commit
kubectl -n image-tests rollout status deployment/glance-api --timeout=300s
kubectl -n image-tests port-forward service/glance-api 19292:9292
```

```bash
python3 lab/check_stage.py
```

3. Record the pod imageID and the authenticated HTTP result. A listening port alone cannot pass this gate. The empty test store can legitimately return an empty images array. For the next release change the digest in Git, repeat the check, revert to the known good digest and verify again. Restart the forward when pods change. Use a new Secret name for configuration revisions. Keep the prior Secret until rollback passes. The single replica and emptyDir store are disposable. Expect interruptions and loss of local image files on replacement.
4. If the startup contract fails, inspect pod events and sanitized logs for missing config files, permissions, socket binding or database migrations. Keep promotion blocked until the API test passes. Capture the reason and the owning team.

## Promote to the reference cloud

Require the completed 03 regression test and an authenticated staging API pass. For the patch exercise, build the source candidate and repeat the image and staging checks before promoting it.

1. Promote only after a pass. Confirm the override name glance_api_image_full in the installed Kolla Glance role. Set it in /etc/kolla/globals.yml to the tested registry image at its digest. From the Kolla venv in ~/kolla-lab run kolla-ansible deploy -i ./all-in-one --tags glance. Verify the running digest, openstack image list and a fresh 03 boot. Remove or restore the override and redeploy to prove rollback. A Git revert only affects the Kubernetes test until the corresponding Kolla change is applied.
2. For the full build exercise, replace the labeled derivative with a [Kolla source build](https://docs.openstack.org/kolla/2026.1/admin/image-building.html) from the matching 2026.1 revision and Debian base. Generate an SBOM, review a vendor advisory, document the affected version, owner and remediation date, then rebuild and retest. Check service permissions and document required grants.

**Pass** — Trace Git revision to registry digest, Kubernetes API response, running reference service, successful VM and rollback. Distinguish the label-only rehearsal from a patched source build. Describe what a complete port to Kubernetes would still require, including service configuration, identity, database migrations, messaging, readiness and image storage.

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
