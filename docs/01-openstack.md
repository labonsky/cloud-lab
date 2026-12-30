# 1 · Boot Debian in OpenStack

Launch `first-vm` in Horizon and verify Debian boots.

## Prepare the host

- [Bootstrap](https://github.com/labonsky/bootstrap-cloud-lab) installs KVM, libvirt and OVMF and prepares the guest SSH key.
- Reconnect over Tailscale SSH in a fresh Zellij session for `libvirt` membership. If needed, clone the repo with `mkdir -p ~/projects && git clone https://github.com/labonsky/cloud-lab.git ~/projects/cloud-lab`.

```fish
cd ~/projects/cloud-lab
and bash host/lab.sh check
```

- Resolve every `FAIL` before deployment. Enter `bash` from Fish for Bash blocks. Run host commands from the repository root.
- For nested KVM, check virtualization in UEFI and `/sys/module/kvm_amd/parameters/nested`.

## Deploy

- Check `virsh -c qemu:///system list --all`. Skip creation if `cloud01` exists. If OpenStack is already deployed, skip the installer too. A rerun can restart services.
- Keep the original Debian base image with both guest disks. If it is missing or empty, creation and rebuild stop while either overlay exists. Keep running guests up, recover the exact original base and check its saved checksum before retrying. Never substitute a newer image.
- If a guest disk or cloud-init seed exists without a managed libvirt definition (including an empty file or broken symlink), `host/lab.sh` blocks `create`, `delete` and `rebuild` and leaves the file untouched. Inspect it before making changes.
- `delete` and `rebuild` also stop unless both the saved and current VM use its disk, and its seed if that file exists. Any `bm01` seed file stops them.
- For a parked lab, use [lifecycle start](../README.md#park-or-restart-the-lab). During initial setup, use `virsh -c qemu:///system start cloud01` for a stopped guest. Only create the VM if absent.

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

## After a cold start

- [Debian 13](https://www.debian.org/releases/trixie/release-notes/issues.en.html) skips `/etc/sysctl.conf` at boot. New deployments use `/etc/sysctl.d/90-kolla.conf`. Pulling this repo alone leaves existing guests unchanged.
- If the VIP is missing, check `sysctl net.ipv4.ip_nonlocal_bind` and `sudo journalctl -b -u kolla-haproxy-container` on the controller. In the lab, the value reverted to `0` and HAProxy exhausted its retries. Restoring `1` and starting HAProxy let Keepalived assign the VIP again.
- **Verified (27 December 2026)** — [The persistence change](https://github.com/labonsky/cloud-lab/pull/26) survived three graceful park and start cycles. All 11 Kolla settings persisted on the last of those boots. The original instance reached its login prompt.
- On 27 December 2026, [Lifecycle #6](https://github.com/labonsky/lifecycle-cloud-lab#live-verification) passed all 20 startup checks without intervention using `cloud-lab` at `2697873` and `lifecycle-cloud-lab` at `78c366b`. The containers were already healthy on the first check.
- The [29 December 2026 cycle](https://labonsky.com/infrastructure/cloud-lab/virtualization#what-the-test-proves) verified base-image protection and Ironic exit status on later revisions.
- **30 December 2026** — After three abrupt VM power-offs during writes, an isolated KVM copy of the controller recovered all 1,487 records acknowledged after `fsync` (4 KiB each). The cloud resource IDs matched after each restart. The physical host stayed on.

## Open Horizon

- On the physical host, replace `INTERNAL_VIP` with `kolla_internal_vip_address` from `kolla/globals.d/10-base.yml`. Check that TCP port 8080 is free and the tailnet policy permits only intended clients.

```fish
sudo tailscale serve status
sudo tailscale serve --bg --tcp=8080 tcp://INTERNAL_VIP:80
```

- To remove only this forward, run `sudo tailscale serve --tcp=8080 off`.

1. On the workstation, open `http://HOST:8080` using the host’s Tailscale name. Read the `kolla-admin` credentials privately in `private/clouds.yaml`. Keep them out of terminal output and Git.
2. Select the admin project and open **Project → Compute → Instances → Launch Instance**.
3. Name the instance `first-vm` and select `debian-13`. Disable **Create New Volume** if shown.
4. Choose `lab.small` and `first-net`, then launch.

## Verify

- Check **Log** for Debian’s login prompt or cloud-init completion.
- Keep the image, flavor and network for [project 2](02-operations.md). Keep `first-vm` for the scheduling exercise and [park and restart](../README.md#park-or-restart-the-lab).

## Recovery

- **After first boot** — fix deployment errors and rerun `host/openstack.sh` on the same VM.
- **Clock out of sync** — check `timedatectl` inside `cloud01` and retry after sync.
- **Horizon unreachable** — run `curl -I http://INTERNAL_VIP/` on the host.
- **Instance launch failed** — inspect the instance’s **Overview** tab.
- **Image check failed** — load the [project CLI](02-operations.md#boot-and-verify). Check `openstack image list --name debian-13`. Resolve API errors first. Wait for an upload in progress. Only for a confirmed abandoned, unused upload, verify its ID, run `openstack image delete IMAGE_ID` and retry setup.
- **Network check failed** — load the same CLI. Check `openstack network list --name first-net` and `openstack subnet list --name first-subnet --long`. Setup needs at most one of each, with `first-subnet` in `first-net` using `192.168.236.0/24`. Identify the owner of a conflict before changing it, then retry. Setup never deletes or edits either one.

### Galaxy outage

- For a Galaxy 503 during `install-deps`, retry on the host with `host/openstack.sh --bundled-collections`. This still needs PyPI and OpenDev. It installs the Ansible 12.3.0 collections separately and gets OpenStack’s Kolla collection from the release requirements.
- The installer sets the search path for this run. In a new Bash session on `cloud01`, restore it before running Kolla manually.

```bash
cd ~ && source ~/kolla/bin/activate
export ANSIBLE_COLLECTIONS_PATH="$HOME/kolla-collections:$HOME/.ansible/collections:/usr/share/ansible/collections"
ansible-config dump | grep COLLECTIONS_PATH
ansible-doc -t filter ansible.utils.ipaddr
```

- When Galaxy recovers, use the normal installer for the next planned deployment. In a manual shell, `unset ANSIBLE_COLLECTIONS_PATH` to return to default discovery.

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
- During a Galaxy HTTP 503 outage, the lab used the collections bundled in Ansible 12.3.0 alongside the installed OpenStack collection. The new installer flag was tested offline.
- After deployment, all 35 containers were running. Docker reported 30 healthy and five without a health status.
- Nova scheduler, conductor and compute were enabled and up. Horizon showed `first-vm` active and running with a fixed IP and no key pair.
- **Project 1 complete.** On 30 December 2026, `first-vm` was ACTIVE on nested KVM. Its serial log showed the cloud-init completion message and a Debian 13 login prompt. We did not check for cloud-init errors or log in over SSH.
