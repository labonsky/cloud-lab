# 4 · Run a Python API on K3s

**Complete.** The API returned `v1 → v2 → v1` through one Service. A replacement pod served `v1` on the same ClusterIP. Cleanup removed the test Service and Deployment.

## Prepare the guest

- Use the [Project 1 host setup](01-openstack.md#prepare-the-host). Run Bash from the repository root. From Fish, enter `bash` first.
- Check `virsh -c qemu:///system list --all`. For a parked lab, use [lifecycle start](../README.md#park-or-restart-the-lab). During initial setup, start a stopped guest with `virsh -c qemu:///system start k8s01`. Only run `sudo host/lab.sh create k8s01` if absent.
- Connect to the management address from [host/lab.sh](../host/lab.sh). Stay in the guest for the remaining exercises.

```bash
guest=$(source host/lab.sh && spec k8s01 && echo "$address")
ssh -o ConnectionAttempts=30 -o ConnectTimeout=5 "lab@$guest"
```

### If SSH fails after creation

- A running domain with an unreachable IP can be rebooting. On the host, compare active and saved firmware and look for repeated reboot events.

```bash
export LIBVIRT_DEFAULT_URI=qemu:///system
virsh dumpxml k8s01 | grep -E '<os[ >]|<loader|<nvram'
virsh dumpxml k8s01 --inactive | grep -E '<os[ >]|<loader|<nvram'
timeout 8s virsh event k8s01 --event reboot --loop
```

- [Fix #21](https://github.com/labonsky/cloud-lab/pull/21) applies UEFI with Secure Boot disabled to both Debian cloud guests. Only the OpenStack guest gets a second network interface.
- **Rebuilding deletes the guest disk.** Save needed data first. The disposable VM recovered after `git pull --ff-only` and `sudo host/lab.sh rebuild k8s01`. Only after a confirmed rebuild, remove the old SSH key with `ssh-keygen -R "$guest"` and reconnect.

## Install K3s

- In the guest, wait for cloud-init. Skip the installer if K3s is already installed. Stop on any failure.

```bash
timeout 240s cloud-init status --wait &&
  curl -fsSL --max-time 60 https://raw.githubusercontent.com/k3s-io/k3s/v1.37.4%2Bk3s1/install.sh -o install-k3s.sh &&
  echo "ed01f89fd977bf20ac1516bbebf8370bf3ddbaa55dac8aba610956a4c78cc00b  install-k3s.sh" | sha256sum -c - &&
  sudo timeout 900s env INSTALL_K3S_VERSION=v1.37.4+k3s1 sh install-k3s.sh
```

- To change the pin, update the URL tag, checksum and `INSTALL_K3S_VERSION` together. Compare the new checksum through two independent sources first.
- To roll back the pin, restore all three previous values. This does not downgrade an installed K3s.

## Deploy the API

- Stay in guest Bash. Wait for node registration and readiness. Stop if a command fails, either name is taken or any pod already matches the Service selector.

```bash
k() { sudo k3s kubectl -n default "$@"; }
k wait --for=create --for=condition=Ready node/k8s01 --timeout=300s &&
  k get deployment/hello service/hello --ignore-not-found &&
  k get pods -l app=hello
```

```bash
k create -f - <<'YAML' &&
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
  k expose deployment hello --port=80 --target-port=8000
```

- If exposure fails, inspect `k get deployment/hello service/hello`. Retry only the expose command if the Service is absent and the Deployment is yours.

## Test the update and rollback

- The first HTTP connection was refused. Check the rollout, then retry the **expected response** through the original Service address. A stale response also fails the check.

```bash
address() { k get service hello -o jsonpath='{.spec.clusterIP}'; }
check_api() {
  local current
  k rollout status deployment/hello --timeout=300s || return 1
  current=$(address) && [[ -n $ip && $current == "$ip" ]] || return 1
  for attempt in {1..30}; do
    if body=$(curl -fsS --max-time 3 "http://$ip") &&
       [[ $body == "{\"version\":\"$1\"}" ]]; then
      echo "PASS $ip $body"
      return 0
    fi
    sleep 2
  done
  echo "Expected $1 on $ip" >&2
  return 1
}
ip=$(address) &&
  [[ -n $ip ]] &&
  check_api v1 &&
  k set env deployment/hello VERSION=v2 &&
  check_api v2 &&
  k rollout undo deployment/hello &&
  check_api v1
```

- If a check fails, inspect `k describe pods -l app=hello` and `k logs deployment/hello`. To reverse the update while still on v2, run `k rollout undo deployment/hello` and check v1 again.

## Verify pod replacement

- Deleting the single replica can briefly interrupt requests. Check that only the test pod is selected and wait for old replicas to terminate before proceeding.

```bash
k get pods -l app=hello
```

```bash
pod() {
  local name
  name=$(k get pods -l app=hello -o name) || return 1
  [[ $name == pod/hello-* && $name != *[[:space:]]* ]] || return 1
  echo "$name"
}
old=$(pod) &&
  k delete "$old" --timeout=120s &&
  check_api v1 &&
  new=$(pod) &&
  [[ $new != "$old" ]] &&
  echo "PASS $old replaced by $new on $ip"
```

- The Service kept its ClusterIP because the Service itself stayed in place. The ReplicaSet created a replacement pod matching the Service selector. Once ready, that pod could receive traffic.

## Remove the test API

- Delete only the resources created above. After reconnecting, redefine `k` in [Deploy the API](#deploy-the-api) and check ownership first. The final query should print nothing. The K3s VM remains intact.

```bash
k delete service/hello deployment/hello --ignore-not-found --timeout=120s &&
  k get service/hello deployment/hello --ignore-not-found
```
