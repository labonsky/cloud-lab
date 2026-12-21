# 5 · Optional platform exercises

## Goal

Use the working lab to reproduce one failure and show recovery. Start with the API from [project 4](04-kubernetes.md).

## Commands

On `k8s01`, watch `sudo k3s kubectl get pods -w` in a second terminal. Remove one API pod and watch the Deployment replace it.

```bash
sudo k3s kubectl delete pod -l app=hello
sudo k3s kubectl rollout status deployment/hello
sudo k3s kubectl get pods -l app=hello
curl -fsS "http://$(sudo k3s kubectl get service hello -o jsonpath='{.spec.clusterIP}')"
```

## Troubleshooting

If the replacement stays pending, inspect `sudo k3s kubectl describe pods -l app=hello`. Record the event that explains the failure and the fix.

## Verification

Record the old and new pod names and the API response. Explain why the service address stayed the same.

**Observed result** — pending.

Pick another exercise only when useful. Automate a repeated step with Ansible, add monitoring, deliver the API through GitOps, or try a disconnected release with a local registry. Practise a restore before attempting an OpenStack update. None of these requires moving Glance.
