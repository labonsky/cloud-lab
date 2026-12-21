# Decisions

**1. Kolla first, Kubernetes for one service.** Kolla gives a working cloud quickly. Moving only Glance to Kubernetes teaches packaging, config, storage and rollback without rebuilding the whole control plane. Revisit when Glance runs well and a second service would teach something new.

**2. The cloud really uses the Kubernetes Glance.** A separate staging copy would be safer, but nothing would depend on it. Here a bad release breaks image access until it is rolled back, which is the point of the exercise. Kolla's own Glance stays installed as the way back.

**3. Both Glance servers share one database, not one image store.** This avoids a second set of credentials and a migration. The cost is that image files must be copied when switching, in either direction. Uploading again is not an alternative: it creates new image IDs, and Glance does not allow a deleted ID to be reused. `checks/glance.py --all` proves every recorded image is readable before a switch.

**4. Ironic with a virtual node.** `bm01` is a VM with an emulated Redfish controller. It covers the enrol, PXE and deploy workflow. It does not cover real firmware, switches or disk cleaning.

**5. k3s with a minimal Flux.** k3s is enough for one node. Releases go through Git so that every change and rollback is a commit, and the cluster corrects manual changes. Only two Flux controllers are installed, and they read a private repo on `k8s01` so that this keeps working offline.

**6. Passwords stay out of Git.** Glance's config is created as a Kubernetes Secret by hand. The deploy repo holds only the manifests and the image digest. The trade-off is that config changes are not versioned. Revisit with SOPS if a second service needs secrets.

**7. Plain HTTP and an open Redfish emulator inside the lab.** Both are reachable only from the host and the lab VMs. Images are pinned by digest. This is not acceptable outside a lab.
