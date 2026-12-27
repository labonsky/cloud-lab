# 1 · Boot Debian in OpenStack

Launch `first-vm` in Horizon and verify Debian boots.

## Prepare the host

- [Bootstrap](https://github.com/labonsky/bootstrap-cloud-lab) installs KVM, libvirt and OVMF and prepares the guest SSH key.
- Reconnect over Tailscale SSH in a fresh Zellij session for `libvirt` membership.

```fish
cd ~/projects/cloud-lab
and bash host/lab.sh check
```

- Resolve every `FAIL` before deployment.
- For nested KVM, check virtualization in UEFI and `/sys/module/kvm_amd/parameters/nested`.

## Deploy

- The lab already has a running `cloud01`. Skip creation if it exists. Check with `virsh -c qemu:///system list --all`.
- For a stopped guest, run `virsh -c qemu:///system start cloud01`. Only create the VM if absent.

```bash
sudo host/lab.sh create cloud01
```

- When ready to deploy OpenStack, run [the installer](../host/openstack.sh) **without sudo**. It retries SSH during startup.
- Accept the new guest’s SSH host key on first connection.

```bash
host/openstack.sh
```

- `cloud01` — the script checks cloud-init and KVM before running [Kolla-Ansible](https://docs.openstack.org/kolla-ansible/2026.1/user/quickstart.html).
- Host — it prepares the CLI, image, flavor and network.

## Open Horizon

- Keep this tunnel open on your workstation. Replace `USER` and `HOST` with your Debian login and Tailscale hostname. Replace `INTERNAL_VIP` with `kolla_internal_vip_address` from `kolla/globals.d/10-base.yml`.

```bash
ssh -N -L 8080:INTERNAL_VIP:80 USER@HOST
```

1. Open [Horizon](http://127.0.0.1:8080/). Use the administrator profile from the local deployment. Keep credentials private.
2. Select the admin project and open **Project → Compute → Instances → Launch Instance**.
3. Name the instance `first-vm` and select `debian-13`. Disable **Create New Volume** if shown.
4. Choose `lab.small` and `first-net`, then launch.

## Verify

- Check **Log** for Debian’s login prompt or cloud-init completion.
- Keep the image, flavor and network for [project 2](02-operations.md). You may delete `first-vm`.

## Recovery

- **After first boot** — fix deployment errors and rerun `host/openstack.sh` on the same VM.
- **Clock out of sync** — check `timedatectl` inside `cloud01` and retry after sync.
- **Horizon unreachable** — run `curl -I http://INTERNAL_VIP/` on the host.
- **Instance launch failed** — inspect the instance’s **Overview** tab.

### Only for “First boot failed”

- Inspect `cloud-init status --long` on `cloud01` and fix the cause.
- **Rebuilding deletes the VM disk.** Save needed data first.
- Replace `GUEST_IP` with the management address from `host/lab.sh`. From the repo root on the host, rebuild and retry.

```bash
sudo host/lab.sh rebuild cloud01 &&
  ssh-keygen -R GUEST_IP &&
  host/openstack.sh
```

## Verified on the lab

- Legacy BIOS repeatedly reset after GRUB. A one-time UEFI boot with guest Secure Boot disabled brought up the same `cloud01` disk.
- SSH worked, cloud-init finished without errors and nested KVM was enabled.
- New `cloud01` deployments request this firmware. The saved domain definition uses UEFI.
- Kolla prechecks passed with 106 OK and zero failures. Host modules use Debian Python for Docker and D-Bus. The default container images are for testing only.
- During a Galaxy HTTP 503 outage, the lab used the collections bundled in Ansible 12.3.0 alongside the installed OpenStack collection. The normal installer still requires Galaxy.
- After deployment, all 35 containers were running. Docker reported 30 healthy and five without a health status. Confirm `nova-compute` is enabled and up before launching `first-vm`.
