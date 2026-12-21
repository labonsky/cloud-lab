# 4 · Glance on Kubernetes

**Goal:** the cloud gets its images from a Glance you package and release yourself, and you can go back.

## Prepare k8s01

```bash
sudo host/lab.sh create k8s01
scp k8s/registries.yaml lab@10.77.0.12:
ssh lab@10.77.0.12
```

On `k8s01`:

```bash
sudo apt install -y docker-registry
sudo tee /etc/docker/registry/config.yml >/dev/null <<'EOF'
version: 0.1
storage:
  filesystem:
    rootdirectory: /var/lib/docker-registry
http:
  addr: :5000
EOF
sudo systemctl restart docker-registry
sudo install -D -m 0644 registries.yaml /etc/rancher/k3s/registries.yaml
curl -sfL https://get.k3s.io | sudo INSTALL_K3S_CHANNEL=stable sh -s - --disable traefik --disable servicelb
sudo k3s kubectl get nodes
```

Back on the host:

```bash
ssh lab@10.77.0.12 sudo cat /etc/rancher/k3s/k3s.yaml | sed 's/127.0.0.1/10.77.0.12/' > private/kubeconfig
chmod 600 private/kubeconfig
export KUBECONFIG=$PWD/private/kubeconfig
```

## Build a release

This starts from the exact image Kolla already runs and labels it with the commit. It is built on `cloud01`, which has Docker.

```bash
release=r1
base=$(ssh lab@10.77.0.11 "sudo docker inspect -f '{{.Image}}' glance_api | xargs sudo docker inspect -f '{{index .RepoDigests 0}}'")
ssh lab@10.77.0.11 "sudo docker build -t 10.77.0.12:5000/glance-api:$release --build-arg BASE=$base --build-arg REVISION=$(git rev-parse HEAD) -" < k8s/Dockerfile
ssh lab@10.77.0.11 "sudo docker push 10.77.0.12:5000/glance-api:$release"
image=$(ssh lab@10.77.0.11 "sudo docker inspect -f '{{index .RepoDigests 0}}' 10.77.0.12:5000/glance-api:$release")
echo "$release $image" | tee -a private/releases.txt
```

## Run and check it before anything depends on it

```bash
k8s/render.sh "$image"
kubectl apply -k private/glance
kubectl -n glance rollout status deploy/glance-api --timeout=300s
python3 checks/glance.py http://10.77.0.12:9292
```

Both Glance servers share a database but not their files, so copy the existing images:

```bash
ssh lab@10.77.0.11 sudo tar -C /var/lib/docker/volumes/glance/_data -cf - images \
  | kubectl -n glance exec -i deploy/glance-api -- tar -C /var/lib/glance -xf -
```

## Switch the cloud over, on cloud01

```bash
source ~/kolla/bin/activate && cd ~
cp ~/globals.d/30-glance-on-k8s.yml /etc/kolla/globals.d/
kolla-ansible reconfigure -i all-in-one --tags glance,nova,nova-cell,ironic
sudo systemctl disable --now kolla-glance_api-container.service
```

Stopping Kolla's Glance is the proof: from now on only Kubernetes can serve an image. Nova caches images, so use a new one. From the host:

```bash
openstack endpoint list --service image
openstack image create debian-13-k8s --public --disk-format qcow2 --container-format bare \
  --file /var/lib/libvirt/images/cloud-lab/debian-13-generic-amd64.qcow2
export TF_VAR_image_id=$(openstack image show debian-13-k8s -f value -c id)
terraform -chdir=tenant apply -replace=openstack_compute_instance_v2.lab
python3 checks/boot.py "$(terraform -chdir=tenant output -raw server_id)"
```

## Release again and roll back

1. Repeat the build with `release=r2`, then render, apply and check it.
2. Take the `r1` line from `private/releases.txt`. Render it, apply it and check again.

A label is enough to practise the mechanics. For a real change, rebuild with a patched package and note which advisory it fixes. Read the release notes first: rolling back an image does not undo a database migration.

**Done when** a VM boots with Kolla's Glance stopped, and both `r2` and the return to `r1` pass the check.

**Undo:** on `cloud01`, delete `/etc/kolla/globals.d/30-glance-on-k8s.yml`, run `sudo systemctl enable --now kolla-glance_api-container.service` and the same `reconfigure` command. Upload again any image added since the switch.

## Result

- Date, commit and digests:
- What I saw:
- What I learned:
