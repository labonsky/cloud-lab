# 01 Rebuild a Linux compute host

**Goal** — Prove that a guest inside cloud01 can use hardware acceleration.

**LLM task**

> Review my sanitized CPU flags, NIC mapping and Ansible recap. Propose a reproducible cloud-init configuration and a test that would catch a missing KVM device. Explain how to keep provider traffic off the management NIC.

**Lead decision** — Decide whether a failure belongs to hardware, the host OS or guest configuration.

1. On the main host record firmware SVM, CPU flags, NIC mapping and storage with lscpu, ip -br link and lsblk. Verify network and GPU support on Debian before committing to a host installation. Keep a known working kernel. Never select NAS data disks for installation.
2. On Debian 13 install the hypervisor tools below. Check that the AMD nested parameter reports 1 or Y. If disabled, enable nested virtualization through the host's kvm_amd configuration at a planned reboot. Do not unload modules while guests run.
3. Create a libvirt NAT management network on an unused subnet, for example 10.77.0.0/24 with gateway .1 and DHCP .100–.199. Create a second isolated L2 bridge without DHCP or IP for provider traffic. No physical VLAN changes are needed.
4. Use a verified [Debian 13 generic amd64 cloud image](https://cloud.debian.org/images/cloud/trixie/latest/) as an immutable base. Save the exact build and verified checksum. Use a fresh writable clone, host-passthrough CPU, two virtio NICs and cloud-init for cloud01. Set the hostname, a key-only sudo user and management address .11 with DNS and gateway. Leave the second NIC unnumbered. Reserve .20 for Kolla.
5. On the management workstation create private/hosts.ini using the example. Check the SSH host key before the first run. Run the role twice. Inside cloud01 confirm svm in /proc/cpuinfo and /dev/kvm. Test a tiny accelerated guest or use the first Nova boot in 02 as final proof.

```bash
sudo apt update
sudo apt install qemu-system-x86 qemu-utils libvirt-daemon-system libvirt-clients virtinst cloud-image-utils ansible-core
sudo virt-host-validate qemu
cat /sys/module/kvm_amd/parameters/nested
```

```ini
[lab_guests]
cloud01 ansible_host=10.77.0.11 ansible_user=lab
```

```bash
ansible-playbook -i private/hosts.ini lab/baseline.yml
ansible-playbook -i private/hosts.ini lab/baseline.yml
```

**Pass** — Second immediate run reports changed=0 and failed=0. Recreate cloud01 once from your saved inputs and repeat. Keep a clean powered-off checkpoint. Record where physical provisioning differs from nested provisioning, including firmware and remote power management.

[Kernel nested virtualization](https://docs.kernel.org/virt/kvm/x86/running-nested-guests.html)

## Completion record

- Status — Unverified
- Git revision and relevant image digest —
- Expected result and observed evidence —
- Agent proposal accepted or rejected, with reason —
- Failure, recovery and retest, if applicable —
- Decision, rejected alternative and escalation owner —
- Remaining risk and handover instructions —
