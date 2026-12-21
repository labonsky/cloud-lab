# 4 · Run a Python API on k3s

## Goal

Deploy a small service, change its response and roll it back. Only the host setup from [project 1](01-openstack.md) is needed.

## Commands

On the host, run `sudo host/lab.sh create k8s01`. Once SSH is available, connect with `ssh lab@10.77.0.12`. Run everything below inside that VM.

```bash
cloud-init status --wait
curl -sfL https://get.k3s.io -o install-k3s.sh
sudo INSTALL_K3S_VERSION=v1.37.4+k3s1 sh install-k3s.sh
sudo k3s kubectl apply -f - <<'YAML'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hello
spec:
  replicas: 1
  selector:
    matchLabels: {app: hello}
  template:
    metadata:
      labels: {app: hello}
    spec:
      containers:
        - name: api
          image: python:3-slim
          env:
            - {name: VERSION, value: v1}
          command: [python, -u, -c]
          args:
            - |
              import os
              from http.server import BaseHTTPRequestHandler, HTTPServer
              class API(BaseHTTPRequestHandler):
                  def do_GET(self):
                      self.send_response(200)
                      self.send_header("Content-Type", "application/json")
                      self.end_headers()
                      self.wfile.write(b'{"version":"' + os.environ["VERSION"].encode() + b'"}\n')
              HTTPServer(("", 8000), API).serve_forever()
          readinessProbe:
            httpGet: {path: /, port: 8000}
YAML
sudo k3s kubectl rollout status deployment/hello
sudo k3s kubectl expose deployment hello --port=80 --target-port=8000
url=http://$(sudo k3s kubectl get service hello -o jsonpath='{.spec.clusterIP}')
curl -fsS --retry 5 --retry-connrefused "$url"
sudo k3s kubectl set env deployment/hello VERSION=v2
sudo k3s kubectl rollout status deployment/hello
curl -fsS --retry 5 --retry-connrefused "$url"
sudo k3s kubectl rollout undo deployment/hello
sudo k3s kubectl rollout status deployment/hello
curl -fsS --retry 5 --retry-connrefused "$url"
```

Then delete the pod and watch Kubernetes replace it:

```bash
sudo k3s kubectl get pods -l app=hello
sudo k3s kubectl delete pod -l app=hello
sudo k3s kubectl rollout status deployment/hello
sudo k3s kubectl get pods -l app=hello
curl -fsS --retry 5 --retry-connrefused "$url"
```

## Troubleshooting

Use `sudo k3s kubectl describe pods` for image and readiness errors. Check `sudo k3s kubectl logs deployment/hello` for Python errors.

## Verification

Expect `v1`, `v2`, then `v1` after rollback and again after replacement. Explain why the pod name changed but the service address did not. For storage practice, mount a PVC and check whether a file survives pod replacement. Clean up the API with `sudo k3s kubectl delete service/hello deployment/hello`.

**Observed result** — pending.
