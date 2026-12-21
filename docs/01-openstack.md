# 1 · Boot Debian in OpenStack

Launch one instance from Horizon. Everything runs on your Debian 13 host. Only the browser and the SSH tunnel run on your workstation.

## Prepare the host

Connect over Tailscale SSH. In Zellij, run `bash` if you use Fish. Install these packages on the host.

```bash
sudo apt update
sudo apt install qemu-system-x86 qemu-utils ovmf libvirt-daemon-system libvirt-clients \
  virtinst cloud-image-utils curl git openssh-client python3-venv
sudo usermod -aG libvirt "$USER"
```

Reconnect and start a fresh Zellij session to pick up the group. In Bash, switch to your checkout of `cloud-lab`. For a fresh checkout, use `git clone https://github.com/labonsky/cloud-lab.git && cd cloud-lab`. SSH from the host to the guests needs its own key.

```bash
[ -f ~/.ssh/id_ed25519.pub ] || ssh-keygen -t ed25519
host/lab.sh check
```

Resolve any `FAIL` first. For nested KVM, check the BIOS virtualization setting and the `nested` parameter of `kvm_amd` or `kvm_intel`.

## Deploy

```bash
sudo host/lab.sh create cloud01
```

Run the next command **without sudo**. It retries the SSH connection while the guest starts. Accept the new guest's SSH host key on first connection.

```bash
host/openstack.sh
```

[The script](../host/openstack.sh) waits for cloud-init, checks nested KVM and runs [Kolla-Ansible](https://docs.openstack.org/kolla-ansible/2026.1/user/quickstart.html) inside `cloud01`. It installs the OpenStack CLI on the host and prepares the image, flavor and network. If setup stops, fix the reported error and rerun `host/openstack.sh`. Keep the existing VM.

## Open Horizon

On your workstation, replace `USER` with your Debian login and `HOST` with the Tailscale name of your Debian host. Leave this tunnel open.

```bash
ssh -N -L 8080:10.77.0.20:80 USER@HOST
```

1. Open [Horizon](http://127.0.0.1:8080/). Use `admin`, domain `Default` if prompted, and the `kolla-admin` password from `private/clouds.yaml` on the host.
2. Select the admin project. Open **Project → Compute → Instances → Launch Instance**.
3. Name it `first-vm`, select the `debian-13` image and turn off **Create New Volume** if shown.
4. Choose `lab.small` and `first-net`. Launch and open the instance's **Log** tab.

## Verify

Look for Debian's login prompt or cloud-init completion. Keep the image, flavor and network for [project 2](02-operations.md). You can delete `first-vm` in Horizon.

If the precheck reports an unsynchronized clock, check `timedatectl` inside `cloud01` and retry after sync. If the dashboard is unreachable, run `curl -I http://10.77.0.20/` on the host to check the tunnel's destination. For a failed launch, inspect the instance's **Overview** tab.

**Observed result** — pending.
