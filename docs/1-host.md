# 1 · Host

**Goal:** build `cloud01` from this repo, delete it, and get the same machine back.

Commands on every page are for bash. If you use another shell, run `bash` first. Run them on the physical host, from the repo root, unless a step says otherwise.

```bash
sudo apt install qemu-system-x86 qemu-utils ovmf libvirt-daemon-system libvirt-clients \
  virtinst cloud-image-utils nftables curl git python3-venv python3-libvirt kubectl ansible-core
sudo usermod -aG libvirt "$USER"    # log out and back in afterwards
```

The lab VMs only accept an SSH key. Tailscale SSH does not create one, so make sure this host has its own:

```bash
[ -f ~/.ssh/id_ed25519.pub ] || ssh-keygen -t ed25519
host/lab.sh check
```

Fix every `FAIL` line before going on. If nested virtualization is off, enable it for `kvm_amd` or `kvm_intel` and reboot at a convenient time.

```bash
sudo host/lab.sh create cloud01
ssh lab@10.77.0.11 'cloud-init status --wait; ls -l /dev/kvm; ip -br addr'
```

Expect `status: done`, a `/dev/kvm` device, `mgmt0` with an address and `prov0` without one. Now prove it can be rebuilt:

```bash
sudo host/lab.sh rebuild cloud01
ssh-keygen -R 10.77.0.11
ssh lab@10.77.0.11 'cloud-init status --wait; ls -l /dev/kvm; ip -br addr'
```

**Done when** the second machine gives the same output as the first.

**Undo:** `sudo host/lab.sh delete cloud01`

The script marks every VM it creates and refuses to delete one without that mark, or one that uses other disks. `rebuild` checks the SSH key and base image before it deletes anything.

## Result

- Date and commit:
- What I saw:
- What I learned:
