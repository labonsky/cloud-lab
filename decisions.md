# Decisions

**1. Kolla first, Kubernetes for one service.** Kolla gives a working cloud quickly. Moving only Glance to Kubernetes teaches packaging, config, storage and rollback without rebuilding the whole control plane. Revisit when Glance runs well and a second service would teach something new.

**2. The cloud really uses the Kubernetes Glance.** A separate staging copy would be safer, but nothing would depend on it. Here a bad release breaks image access until it is rolled back, which is the point of the exercise. Kolla's own Glance stays installed as the way back.

**3. Both Glance servers share one database, not one image store.** This avoids a second set of credentials and a migration. Images uploaded after the switch exist only on Kubernetes, so they must be uploaded again after going back.

**4. Ironic with a virtual node.** `bm01` is a VM with an emulated Redfish controller. It covers the enrol, PXE and deploy workflow. It does not cover real firmware, switches or disk cleaning.

**5. k3s and `kubectl apply -k`.** One node and one service do not justify kubeadm or a GitOps controller. Add GitOps if a second cluster or person appears.

**6. Plain HTTP and an open Redfish emulator inside the lab.** Both are reachable only from the host and the lab VMs. Images are pinned by digest. This is not acceptable outside a lab.
