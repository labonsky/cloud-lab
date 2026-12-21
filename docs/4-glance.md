# 4 · Glance on Kubernetes

**Goal:** the cloud gets its images from a Glance you package and release through Git, and you can go back.

## Prepare k8s01

The playbook installs the registry, k3s and a private Git repo. Flux gets its own key, which can only read that repo.

```bash
sudo host/lab.sh create k8s01
ssh lab@10.77.0.12 cloud-init status --wait
ssh-keygen -t ed25519 -N '' -C flux -f private/flux_ed25519
ansible-playbook -i 10.77.0.12, -u lab k8s/setup.yml
ansible-playbook -i 10.77.0.12, -u lab k8s/setup.yml    # must report changed=0

ssh lab@10.77.0.12 sudo cat /etc/rancher/k3s/k3s.yaml | sed 's/127.0.0.1/10.77.0.12/' > private/kubeconfig
chmod 600 private/kubeconfig
export KUBECONFIG=$PWD/private/kubeconfig
git clone lab@10.77.0.12:deploy.git private/deploy
```

Install the [Flux CLI](https://fluxcd.io/flux/installation/), then:

```bash
flux install --components=source-controller,kustomize-controller
flux create secret git deploy --url=ssh://lab@10.77.0.12/home/lab/deploy.git \
  --private-key-file=private/flux_ed25519
kubectl apply -f k8s/flux.yaml
```

## Release r1

`release.sh` starts from the exact image Kolla runs, builds on `cloud01`, pushes to the registry and records the digest in `private/releases.txt`. It refuses to reuse a name or produce the same image twice.

```bash
k8s/config.sh
kubectl create namespace glance
kubectl -n glance create secret generic glance-config --from-file=private/glance-config

k8s/release.sh r1
k8s/promote.sh r1
flux reconcile kustomization glance --with-source
kubectl -n glance exec deploy/glance-api -- cat /etc/lab-release    # r1
```

Check it before anything depends on it, then copy the existing images across. Both Glance servers share a database but not their files. Do not upload or delete images until the switch is finished.

```bash
python3 checks/glance.py http://10.77.0.12:9292
ssh lab@10.77.0.11 sudo tar -C /var/lib/docker/volumes/glance/_data -cf - images \
  | kubectl -n glance exec -i deploy/glance-api -- tar -C /var/lib/glance -xf -
python3 checks/glance.py --all http://10.77.0.12:9292
```

## Switch the cloud over

On `cloud01`:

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

## Release r2 and roll back

```bash
k8s/release.sh r2 && k8s/promote.sh r2
flux reconcile kustomization glance --with-source
kubectl -n glance exec deploy/glance-api -- cat /etc/lab-release    # r2
python3 checks/glance.py http://10.77.0.12:9292

git -C private/deploy revert --no-edit HEAD && git -C private/deploy push origin HEAD:main
flux reconcile kustomization glance --with-source
kubectl -n glance exec deploy/glance-api -- cat /etc/lab-release    # r1
python3 checks/glance.py --all http://10.77.0.12:9292
```

`r2` differs only by its release name, which is enough to practise the mechanics. The real patch comes in [milestone 5](5-operations.md). Also try changing something by hand with `kubectl` and watch Flux put it back.

## Go back to Kolla's Glance

Practise this once. Image files must return before the switch, or newer images will exist only as database records. Stop uploads first.

1. On `cloud01`: `sudo systemctl enable --now kolla-glance_api-container.service`
2. On the host, copy the files back and prove that Kolla's Glance can read every image, with the same IDs:

   ```bash
   kubectl -n glance exec deploy/glance-api -- tar -C /var/lib/glance -cf - images \
     | ssh lab@10.77.0.11 sudo tar -C /var/lib/docker/volumes/glance/_data --numeric-owner -xf -
   python3 checks/glance.py --all http://10.77.0.11:9292
   ```

3. Only if that passes, on `cloud01`: delete `/etc/kolla/globals.d/30-glance-on-k8s.yml` and run the same `reconfigure` command.
4. On the host: boot `debian-13-k8s` again with the boot check. Then repeat the switch to Kubernetes, starting with the image copy.

**Done when** a VM boots with Kolla's Glance stopped, `r2` is released and reverted through Git, and going back to Kolla keeps every image ID working.

## Result

- Date, commit and digests:
- What I saw:
- What I learned:
