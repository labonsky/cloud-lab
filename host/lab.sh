#!/usr/bin/env bash
# Build and rebuild the lab VMs on the physical Debian 13 host.
# Only touches the VMs, networks and files named in this script.
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DIR=/var/lib/libvirt/images/cloud-lab
IMAGE_URL=https://cloud.debian.org/images/cloud/trixie/latest
IMAGE=debian-13-generic-amd64.qcow2
MARK="managed-by: cloud-lab"   # Written into each VM's description. See require_ours.
TOOLS="virsh virt-install qemu-img cloud-localds nft curl"
export LIBVIRT_DEFAULT_URI=qemu:///system

usage() {
  cat <<'USAGE'
Usage: sudo host/lab.sh COMMAND
  check             Read-only host checks
  create VM         Create cloud01, k8s01 or bm01
  delete VM         Delete that VM and its disk
  rebuild VM        Delete, then create
  offline | online  Block or restore internet access for the lab VMs
USAGE
}
die() { echo "error: $*" >&2; exit 1; }
need_root() { [ "$(id -u)" -eq 0 ] || die "run this command with sudo"; }

# Sets: vcpus, memory (MiB), disk, address (empty for bm01)
spec() {
  case "${1:-}" in
    cloud01) vcpus=12 memory=65536 disk=300G address=10.77.0.11 ;;
    k8s01)   vcpus=4  memory=16384 disk=100G address=10.77.0.12 ;;
    bm01)    vcpus=2  memory=4096  disk=20G  address="" ;;
    *) die "VM must be cloud01, k8s01 or bm01" ;;
  esac
}

mac() { # NAME NIC
  case "$1" in
    cloud01) echo "52:54:00:77:11:0$2" ;;
    k8s01)   echo "52:54:00:77:12:0$2" ;;
    bm01)    echo "52:54:00:77:21:0$2" ;;
  esac
}

bad=0
report() { # DESCRIPTION COMMAND...
  local text=$1
  shift
  if ( "$@" ) >/dev/null 2>&1; then echo "ok    $text"; else echo "FAIL  $text"; bad=1; fi
}
is_debian_13() { grep -q '^ID=debian' /etc/os-release && grep -q '^VERSION_ID="13"' /etc/os-release; }
is_nested() { # Only one of the two files exists on a given machine.
  local file
  for file in "${KVM_MODULES:-/sys/module}"/kvm_{amd,intel}/parameters/nested; do
    if [ -r "$file" ] && grep -qxE '1|Y' "$file"; then return 0; fi
  done
  return 1
}
has_memory() { [ "$(awk '/MemAvailable/ {print int($2 / 1048576)}' /proc/meminfo)" -ge 90 ]; }
has_tool() { PATH=$PATH:/usr/sbin:/sbin command -v "$1"; }
subnets_free() { ! ip -4 route show | grep -v 'dev virbr-lab' | grep -qE '^10\.7[78]\.0\.'; }

check() {
  local tool
  report "Debian 13" is_debian_13
  report "/dev/kvm exists" test -c /dev/kvm
  report "nested virtualization enabled" is_nested
  report "90 GiB of memory available" has_memory
  for tool in $TOOLS; do report "$tool installed" has_tool "$tool"; done
  report "SSH public key found" ssh_key
  report "10.77.0.0/24 and 10.78.0.0/24 not used elsewhere" subnets_free
  return "$bad"
}

networks() {
  local net
  for net in lab-mgmt lab-provider; do
    virsh net-info "$net" >/dev/null 2>&1 || virsh net-define "$HERE/$net.xml"
    virsh net-list --name | grep -x "$net" >/dev/null || virsh net-start "$net"
    virsh net-autostart "$net" >/dev/null
  done
}

# Downloads once and then stays fixed, so every rebuild uses the same image.
base_image() {
  local want got
  install -d -m 0711 "$DIR"
  if [ -f "$DIR/$IMAGE" ]; then return; fi
  curl -fL --output "$DIR/$IMAGE.part" "$IMAGE_URL/$IMAGE"
  want=$(curl -fsSL "$IMAGE_URL/SHA512SUMS" | awk -v f="$IMAGE" '$2 == f {print $1}')
  got=$(sha512sum "$DIR/$IMAGE.part" | cut -d' ' -f1)
  if [ -z "$want" ] || [ "$want" != "$got" ]; then die "image checksum does not match"; fi
  mv "$DIR/$IMAGE.part" "$DIR/$IMAGE"
}

ssh_key() {
  local home file
  home=$(getent passwd "${SUDO_USER:-$(id -un)}" | cut -d: -f6)
  file=${LAB_SSH_KEY:-$home/.ssh/id_ed25519.pub}
  [ -s "$file" ] || die "no public key at $file. Create one with ssh-keygen -t ed25519, or set LAB_SSH_KEY"
  head -n1 "$file"
}

user_data() { # NAME KEY
  local text
  text=$(<"$HERE/user-data.yaml")
  text=${text//@NAME@/"$1"}
  printf '%s\n' "${text//@SSH_KEY@/"$2"}"
}

network_config() { # NAME ADDRESS
  cat <<NET
version: 2
ethernets:
  mgmt0:
    match: {macaddress: "$(mac "$1" 0)"}
    set-name: mgmt0
    addresses: [$2/24]
    routes: [{to: default, via: 10.77.0.1}]
    nameservers: {addresses: [10.77.0.1]}
NET
  if [ "$1" = cloud01 ]; then
    cat <<NET
  prov0:
    match: {macaddress: "$(mac "$1" 1)"}
    set-name: prov0
    dhcp4: false
    dhcp6: false
    link-local: []
    optional: true
NET
  fi
}

bm01_xml() {
  spec bm01
  virt-install --name bm01 --vcpus "$vcpus" --memory "$memory" --cpu host-passthrough \
    --osinfo linux2022 --graphics none --metadata "description=$MARK" --print-xml 1 \
    --boot "firmware=efi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no,boot0.dev=network,boot1.dev=hd" \
    --disk "path=$DIR/bm01.qcow2,format=qcow2,bus=virtio" \
    --network "network=lab-provider,model=virtio,mac=$(mac bm01 0)"
}

exists() { virsh dominfo "$1" >/dev/null 2>&1; }

# Stops unless the VM carries our mark and all its disks are ours. A matching name is not enough.
require_ours() {
  local name=$1 disk disks
  if ! exists "$name"; then return; fi
  if [ "$(virsh desc "$name" --config)" != "$MARK" ]; then
    die "$name was not created by this script. Nothing was changed."
  fi
  disks=$(virsh domblklist "$name" --inactive --details | awk 'NR > 2 && NF >= 4 && $4 != "-" {print $4}')
  while read -r disk; do
    case "$disk" in
      "" | "$DIR/$name.qcow2" | "$DIR/$name-seed.iso") ;;
      *) die "$name uses $disk, which is not a lab disk. Nothing was changed." ;;
    esac
  done <<< "$disks"
}

# Everything that could make create fail, checked before rebuild deletes anything.
preflight() {
  local tool
  for tool in $TOOLS; do has_tool "$tool" >/dev/null || die "$tool is not installed"; done
  if [ "$1" != bm01 ]; then
    ssh_key >/dev/null
    base_image
  fi
}

create() {
  local name=$1 key tmp nics
  spec "$name"
  if exists "$name"; then die "$name already exists"; fi
  if [ -e "$DIR/$name.qcow2" ]; then die "$DIR/$name.qcow2 already exists"; fi

  if [ "$name" = bm01 ]; then
    networks
    install -d -m 0711 "$DIR"
    qemu-img create -q -f qcow2 "$DIR/bm01.qcow2" "$disk"
    bm01_xml | virsh define /dev/stdin
    echo "bm01 is defined and switched off. Ironic will power it on."
    return
  fi

  key=$(ssh_key)
  networks
  qemu-img create -q -f qcow2 -F qcow2 -b "$DIR/$IMAGE" "$DIR/$name.qcow2" "$disk"
  tmp=$(mktemp -d)
  user_data "$name" "$key" > "$tmp/user-data"
  network_config "$name" "$address" > "$tmp/network-config"
  printf 'instance-id: %s-%s\nlocal-hostname: %s\n' "$name" "$(date +%s)" "$name" > "$tmp/meta-data"
  cloud-localds --network-config="$tmp/network-config" "$DIR/$name-seed.iso" "$tmp/user-data" "$tmp/meta-data"
  nics=(--network "network=lab-mgmt,model=virtio,mac=$(mac "$name" 0)")
  if [ "$name" = cloud01 ]; then
    nics+=(--network "network=lab-provider,model=virtio,mac=$(mac "$name" 1)")
  fi
  virt-install --name "$name" --vcpus "$vcpus" --memory "$memory" --cpu host-passthrough \
    --osinfo linux2022 --import --graphics none --noautoconsole --metadata "description=$MARK" \
    --disk "path=$DIR/$name.qcow2,bus=virtio" --disk "path=$DIR/$name-seed.iso,device=cdrom" \
    "${nics[@]}"
  echo "When it has booted: ssh lab@$address"
  echo "After a rebuild, clear the old host key first: ssh-keygen -R $address"
}

delete() {
  local name=$1
  spec "$name"
  require_ours "$name"
  if exists "$name"; then
    virsh destroy "$name" >/dev/null 2>&1 || true
    virsh undefine "$name" --nvram
  fi
  rm -f "${DIR:?}/${name:?}.qcow2" "${DIR:?}/${name:?}-seed.iso"
}

# Drops only traffic routed out of the lab network. VM-to-VM traffic and the host are unaffected.
offline() {
  if nft list table inet cloud_lab_offline >/dev/null 2>&1; then die "already offline"; fi
  nft -f - <<'NFT'
table inet cloud_lab_offline {
  chain forward {
    type filter hook forward priority -10; policy accept;
    iifname "virbr-lab" oifname != "virbr-lab" drop
  }
}
NFT
  echo "Lab VMs are offline. Undo with: sudo host/lab.sh online"
}
online() { nft delete table inet cloud_lab_offline; echo "Lab VMs are online."; }

main() {
  local cmd=${1:-}
  case "$cmd" in
    check) check ;;
    create) need_root; spec "${2:-}"; preflight "$2"; create "$2" ;;
    delete) need_root; spec "${2:-}"; delete "$2" ;;
    rebuild) need_root; spec "${2:-}"; require_ours "$2"; preflight "$2"; delete "$2"; create "$2" ;;
    offline | online) need_root; "$cmd" ;;
    *) usage; exit 2 ;;
  esac
}

# Lets the tests source this file without running a command.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi
