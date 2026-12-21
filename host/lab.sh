#!/usr/bin/env bash
# Build and rebuild the lab VMs on the physical Debian 13 host.
# Only touches the VMs, networks and files named in this script.
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DIR=/var/lib/libvirt/images/cloud-lab
IMAGE_URL=https://cloud.debian.org/images/cloud/trixie/latest
IMAGE=debian-13-generic-amd64.qcow2
MARK="managed-by: cloud-lab"   # Written into each VM's description. See require_ours.
TOOLS="virsh virt-install qemu-img cloud-localds curl"
export LIBVIRT_DEFAULT_URI=qemu:///system

usage() {
  cat <<'USAGE'
Usage: host/lab.sh check | sudo host/lab.sh COMMAND VM
  check             Read-only host checks
  create VM         Create cloud01, k8s01 or bm01
  delete VM         Delete that VM and its disk
  rebuild VM        Delete, then create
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
has_memory() { awk '/MemAvailable/ {exit ($2 < 64 * 1048576)}' /proc/meminfo; }
has_tool() { PATH=$PATH:/usr/sbin:/sbin command -v "$1"; }
subnets_free() { ! ip -4 route show | grep -v 'dev virbr-lab' | grep -qE '^10\.7[78]\.0\.'; }

check() {
  local tool
  report "Debian 13" is_debian_13
  report "/dev/kvm exists" test -c /dev/kvm
  report "nested virtualization enabled" is_nested
  report "64 GiB available for cloud01" has_memory
  for tool in $TOOLS; do report "$tool installed" has_tool "$tool"; done
  report "system libvirt reachable" virsh list --all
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
  if [ -s "$DIR/$IMAGE" ]; then
    qemu-img info -f qcow2 "$DIR/$IMAGE" >/dev/null || die "Cannot open cached image $DIR/$IMAGE"
    return
  fi
  curl -fL --output "$DIR/$IMAGE.part" "$IMAGE_URL/$IMAGE"
  want=$(curl -fsSL "$IMAGE_URL/SHA512SUMS" | awk -v f="$IMAGE" '{sub(/^\*/, "", $2); sub(/^\.\//, "", $2)} $2 == f {print $1}')
  got=$(sha512sum "$DIR/$IMAGE.part" | cut -d' ' -f1)
  if [ -z "$want" ] || [ "$want" != "$got" ]; then die "image checksum does not match"; fi
  mv "$DIR/$IMAGE.part" "$DIR/$IMAGE"
}

ssh_key() {
  local home file
  home=$(getent passwd "${SUDO_USER:-$(id -un)}" | cut -d: -f6)
  file=${LAB_SSH_KEY:-$home/.ssh/id_ed25519.pub}
  [ -s "$file" ] || die "no public key at $file. Create one with ssh-keygen -t ed25519, or set LAB_SSH_KEY"
  # Ignore the optional comment, which can contain YAML quoting characters.
  awk 'NR == 1 {if (NF < 2) exit 1; print $1, $2}' "$file" || die "Invalid public key in $file"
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
    routes: [{to: 0.0.0.0/0, via: 10.77.0.1}]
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
  virt-install --name bm01 --vcpus "$vcpus" --memory "$memory" --cpu host-passthrough \
    --osinfo linux2022 --graphics none --metadata "description=$MARK" --print-xml 1 \
    --boot "firmware=efi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no,boot0.dev=network,boot1.dev=hd" \
    --disk "path=$DIR/bm01.qcow2,format=qcow2,bus=virtio" \
    --network "network=lab-provider,model=virtio,mac=$(mac bm01 0)"
}

# Stops if libvirt does not answer, so "cannot tell" is never treated as "does not exist".
exists() {
  local names
  names=$(virsh list --all --name) || die "cannot reach libvirt. Nothing was changed."
  grep -Fxq -- "$1" <<< "$names"
}

# Stops unless the VM carries our mark and all its disks are ours. A matching name is not enough.
require_ours() {
  local name=$1 disk disks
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

# Check prerequisites before replacing an existing guest.
preflight() {
  local tool
  for tool in $TOOLS; do has_tool "$tool" >/dev/null || die "$tool is not installed"; done
  if [ "$1" != bm01 ]; then
    ssh_key >/dev/null
    base_image
  fi
}

create() (
  local name=$1 key tmp nics
  if exists "$name"; then die "$name already exists"; fi
  if [ -e "$DIR/$name.qcow2" ]; then
    die "$DIR/$name.qcow2 is left over from an earlier VM. Remove it with: sudo host/lab.sh delete $name"
  fi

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
  trap 'rm -rf "$tmp"' EXIT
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
)

delete() {
  local name=$1
  if exists "$name"; then
    require_ours "$name"
    virsh destroy "$name" >/dev/null 2>&1 || true
    virsh undefine "$name" --nvram
  fi
  rm -f "${DIR:?}/${name:?}.qcow2" "${DIR:?}/${name:?}-seed.iso"
}

main() {
  local cmd=${1:-} name=${2:-}
  case "$cmd" in
    check) check ;;
    delete) need_root; spec "$name"; delete "$name" ;;
    create|rebuild)
      need_root
      spec "$name"
      preflight "$name"
      if [ "$cmd" = rebuild ]; then delete "$name"; fi
      create "$name"
      ;;
    *) usage; exit 2 ;;
  esac
}

# Lets the tests source this file without running a command.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi
