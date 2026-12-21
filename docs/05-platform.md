# 5 · Optional platform exercises

## Goal

Use the working lab to reproduce one failure and show recovery. Start with the API from [project 4](04-kubernetes.md).

## Commands

On `k8s01`, watch `sudo k3s kubectl get pods -w` in a second terminal. Remove one API pod and watch the Deployment replace it.

```bash
sudo k3s kubectl get pods -l app=hello
sudo k3s kubectl delete pod -l app=hello
sudo k3s kubectl wait --for=condition=Ready pod -l app=hello --timeout=120s
sudo k3s kubectl get pods -l app=hello
curl -fsS --retry 5 --retry-connrefused "http://$(sudo k3s kubectl get service hello -o jsonpath='{.spec.clusterIP}')"
```

## Troubleshooting

If the replacement stays pending, inspect `sudo k3s kubectl describe pods -l app=hello`. Record the event that explains the failure and the fix.

## Verification

Record the old and new pod names and the API response. Explain why the service address stayed the same.

Clean up with `sudo k3s kubectl delete service/hello deployment/hello`.

**Observed result** — pending.

## Later

Start these once projects 1 to 4 have run. They were written earlier and never tested, so expect to adjust them. Use the current `host/lab.sh`, not the old copy.

| Topic | Starting point |
| --- | --- |
| Run an OpenStack service image on Kubernetes, released and rolled back through GitOps | [Glance on Kubernetes](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/4-glance.md) |
| Set up a machine with Ansible | [k8s01 playbook](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/k8s/setup.yml) |
| Backup and restore, a security patch, an OpenStack update | [Operations](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/5-operations.md) |
| Release without internet access | [Offline release](https://github.com/labonsky/cloud-lab/blob/992c4d7421c0c547041050b4f726634d2f0262bbb4c92f54108769e8487de0e4/docs/5-operations.md#offline-release) |

Practise a restore before attempting an OpenStack update.
