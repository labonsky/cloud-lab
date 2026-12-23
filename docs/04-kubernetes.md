# 4 · Run a Python API on K3s

## Prepare the VM

- Complete [project 1 host setup](01-openstack.md#prepare-the-host).
- On the host, run `sudo host/lab.sh create k8s01`.
- Connect with `ssh lab@10.77.0.12`. Stay in this VM.

```bash
cloud-init status --wait
curl -sfL https://get.k3s.io -o install-k3s.sh
sudo INSTALL_K3S_VERSION=v1.37.4+k3s1 sh install-k3s.sh
```

## Deploy the API

- Keep the same shell for `$url`.

```bash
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
```

## Update and roll back

- Confirm `v1`, then change the response to `v2`.

```bash
sudo k3s kubectl set env deployment/hello VERSION=v2
sudo k3s kubectl rollout status deployment/hello
curl -fsS --retry 5 --retry-connrefused "$url"
```

- Confirm `v2`, then roll back to `v1`.

```bash
sudo k3s kubectl rollout undo deployment/hello
sudo k3s kubectl rollout status deployment/hello
curl -fsS --retry 5 --retry-connrefused "$url"
```

## Verify pod replacement

```bash
sudo k3s kubectl get pods -l app=hello
sudo k3s kubectl delete pod -l app=hello
sudo k3s kubectl rollout status deployment/hello
sudo k3s kubectl get pods -l app=hello
curl -fsS --retry 5 --retry-connrefused "$url"
```

- Expect `v1`, a new pod name and the same service address. Explain why.
- For storage practice, check whether a file on a PVC survives pod replacement.

## Troubleshooting

- **Image or readiness errors** — run `sudo k3s kubectl describe pods`.
- **Python errors** — run `sudo k3s kubectl logs deployment/hello`.

## Remove the API

```bash
sudo k3s kubectl delete service/hello deployment/hello
```

**Observed result** — pending.
