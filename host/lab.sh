#!/usr/bin/env bash
# Build and rebuild the lab VMs on the physical Debian 13 host.
# Only touches the VMs, networks and files named in this script.
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
DIR=/var/lib/libvirt/images/cloud-lab
IMAGE_URL=https://cloud.debian.org/images/cloud/trixie/latest
IMAGE=debian-13-generic-amd64.qcow2
MARK="managed-by: cloud-lab"   # Written into each VM's description. See require_ours.
TOOLS="virsh virt-install qemu-img cloud-localds curl ssh-keygen"
PROVIDER_PREFIX=10.78.0
export LIBVIRT_DEFAULT_URI=qemu:///system

usage() {
  cat <<'USAGE'
Usage: host/lab.sh check             Read-only host checks
       sudo host/lab.sh create VM    Create cloud01, k8s01 or bm01
       sudo host/lab.sh delete VM    Delete that VM and its disk
       sudo host/lab.sh rebuild VM   Delete, then create (cloud01 or k8s01)
USAGE
}
die() { echo "error: $*" >&2; exit 1; }

# Sets the values the functions below use. Memory is in MiB. OpenStack gives bm01 its address.
spec() {
  name=${1:-}
  case "$name" in
    cloud01) vcpus=12 memory=65536 size=300G mac=52:54:00:77:11 address=10.77.0.11 ;;
    k8s01)   vcpus=4  memory=16384 size=100G mac=52:54:00:77:12 address=10.77.0.12 ;;
    bm01)    vcpus=2  memory=4096  size=20G  mac=52:54:00:77:21 address="" ;;
    *) die "VM must be cloud01, k8s01 or bm01" ;;
  esac
  disk=$DIR/$name.qcow2
  seed=$DIR/$name-seed.iso
}

bad=0
report() { # DESCRIPTION COMMAND...
  local text=$1
  shift
  if ( "$@" ) >/dev/null 2>&1; then echo "ok    $text"; else echo "FAIL  $text"; bad=1; fi
}
is_debian_13() { grep -q '^ID=debian' /etc/os-release && grep -q '^VERSION_ID="13"' /etc/os-release; }
is_nested() { grep -qxE '1|Y' /sys/module/kvm_amd/parameters/nested; }
has_memory() { [ "$(awk '/MemAvailable/ {print int($2 / 1048576)}' /proc/meminfo)" -ge 70 ]; }
subnets_free() {
  local subnet routes
  for subnet in 10.77.0.0/24 "$PROVIDER_PREFIX.0/24"; do
    # root finds more specific routes, match finds covering routes.
    routes=$(ip -4 route show root "$subnet") || return 1
    routes+=$'\n'$(ip -4 route show match "$subnet") || return 1
    if grep -Ev '^(default |$|10\.77\.0\.0/24 dev virbr-lab( |$))' <<< "$routes" >/dev/null; then
      return 1
    fi
  done
}

check() {
  local tool
  report "Debian 13" is_debian_13
  report "/dev/kvm exists" test -c /dev/kvm
  report "nested virtualization enabled" is_nested
  report "70 GiB of memory free, enough to create cloud01" has_memory
  for tool in $TOOLS; do report "$tool installed" command -v "$tool"; done
  report "system libvirt reachable" virsh list --all
  report "SSH public key found" ssh_key
  report "10.77.0.0/24 and 10.78.0.0/24 not used elsewhere" subnets_free
  return "$bad"
}

ssh_key() {
  local file key
  file=$(getent passwd "${SUDO_USER:-$(id -un)}" | cut -d: -f6)/.ssh/id_ed25519.pub
  [ -s "$file" ] || die "no public key at $file. Create one with: ssh-keygen -t ed25519"
  # Ignore the optional comment, which can contain YAML quoting characters.
  key=$(awk 'NR != 1 || $1 != "ssh-ed25519" {exit 1} {print $1, $2}' "$file") || die "Invalid public key in $file"
  ssh-keygen -lf - <<< "$key" >/dev/null || die "Invalid public key in $file"
  echo "$key"
}

# Downloads once and then stays fixed, so every rebuild uses the same image.
base_image() {
  local want got overlay
  if [ -s "$DIR/$IMAGE" ]; then
    qemu-img info -f qcow2 "$DIR/$IMAGE" >/dev/null || die "Cannot open cached image $DIR/$IMAGE"
    return
  fi
  # Both overlays read unchanged blocks from this exact base, even while parked.
  for overlay in "$DIR/cloud01.qcow2" "$DIR/k8s01.qcow2"; do
    if [ -e "$overlay" ] || [ -L "$overlay" ]; then
      die "$overlay exists. Restore the original $DIR/$IMAGE before continuing. Keep running guests up."
    fi
  done
  curl -fL --output "$DIR/$IMAGE.part" --max-time 1800 "$IMAGE_URL/$IMAGE"
  want=$(curl -fsSL --max-time 60 "$IMAGE_URL/SHA512SUMS" | awk -v f="$IMAGE" '{sub(/^\*/, "", $2); sub(/^\.\//, "", $2)} $2 == f {print $1}')
  got=$(sha512sum "$DIR/$IMAGE.part" | cut -d' ' -f1)
  if [ -z "$want" ] || [ "$want" != "$got" ]; then die "image checksum does not match"; fi
  mv "$DIR/$IMAGE.part" "$DIR/$IMAGE"
}

# Checked before rebuild deletes anything, so a missing tool or key cannot cost you a VM.
preflight() {
  local tool file
  for tool in $TOOLS; do command -v "$tool" >/dev/null || die "$tool is not installed"; done
  install -d -m 0711 "$DIR"
  for file in "$HERE"/lab-{mgmt,provider}.xml; do
    [ -s "$file" ] || die "Missing network definition: $file"
  done
  if [ "$name" != bm01 ]; then
    [ -s "$HERE/user-data.yaml" ] || die "Missing cloud-init template"
    ssh_key >/dev/null
    base_image
  fi
}

# Stops if libvirt does not answer, so "cannot tell" is never treated as "does not exist".
exists() {
  local names
  names=$(virsh list --all --name) || die "cannot reach libvirt. Nothing was changed."
  grep -Fxq -- "$name" <<< "$names"
}

# Stops unless the VM carries our mark and all its disks are ours. A matching name is not enough.
require_ours() {
  local desc path paths
  desc=$(virsh desc "$name" --config) || die "cannot check $name description. Nothing was changed."
  if [ "$desc" != "$MARK" ]; then
    die "$name was not created by this script. Nothing was changed."
  fi
  # A hot-plugged disk can be absent from the saved definition. require_attached reuses both lists.
  saved_paths=$(virsh domblklist "$name" --inactive --details | disk_paths) || die "cannot read the saved disks of $name. Nothing was changed."
  current_paths=$(virsh domblklist "$name" --details | disk_paths) || die "cannot read the current disks of $name. Nothing was changed."
  paths=$saved_paths$'\n'$current_paths
  while read -r path; do
    case "$path" in
      "" | "$disk" | "$seed") ;;
      *) die "$name uses $path, which is not a lab disk. Nothing was changed." ;;
    esac
  done <<< "$paths"
}

disk_paths() {
  awk 'NR > 2 && NF {if (NF != 4) exit 1; if ($4 != "-") print $4}'
}

# Sets owned to the files delete may remove. The saved and current VM must both use each one.
# Run require_ours first. Separate from it, so a stray file only blocks delete and rebuild.
require_attached() {
  local path
  owned=("$disk")
  if [ -e "$seed" ] || [ -L "$seed" ]; then
    if [ "$name" = bm01 ]; then die "$seed exists, but bm01 never has a seed. Inspect it. Nothing was changed."; fi
    owned+=("$seed")
  fi
  for path in "${owned[@]}"; do
    if ! grep -Fxq -- "$path" <<< "$saved_paths" || ! grep -Fxq -- "$path" <<< "$current_paths"; then
      die "$path is not attached to both the saved and current $name. Inspect it. Nothing was changed."
    fi
  done
}

networks() {
  local net defined active
  defined=$(virsh net-list --all --name)
  active=$(virsh net-list --name)
  for net in lab-mgmt lab-provider; do
    grep -Fxq "$net" <<< "$defined" || virsh net-define "$HERE/$net.xml"
    grep -Fxq "$net" <<< "$active" || virsh net-start "$net"
    virsh net-autostart "$net" >/dev/null
  done
}

user_data() { # KEY
  local text
  text=$(<"$HERE/user-data.yaml")
  text=${text//@NAME@/"$name"}
  printf '%s\n' "${text//@SSH_KEY@/"$1"}"
}

network_config() {
  cat <<NET
version: 2
ethernets:
  mgmt0:
    match: {macaddress: "$mac:00"}
    set-name: mgmt0
    addresses: [$address/24]
    routes: [{to: 0.0.0.0/0, via: 10.77.0.1}]
    nameservers: {addresses: [10.77.0.1]}
NET
  if [ "$name" = cloud01 ]; then
    cat <<NET
  prov0:
    match: {macaddress: "$mac:01"}
    set-name: prov0
    dhcp4: false
    dhcp6: false
    link-local: []
    optional: true
NET
  fi
}

install_vm() { # EXTRA VIRT-INSTALL OPTIONS...
  virt-install --name "$name" --vcpus "$vcpus" --memory "$memory" --cpu host-passthrough \
    --osinfo linux2022 --graphics none --metadata "description=$MARK" \
    --disk "path=$disk,format=qcow2,bus=virtio" "$@"
}

require_no_files() {
  local path
  for path in "$disk" "$seed"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
      die "$path exists without a managed $name VM. Inspect it before continuing. The file was left intact."
    fi
  done
}

create() (
  local key tmp options
  if exists; then die "$name already exists"; fi
  require_no_files
  if [ "$1" = create ]; then networks; fi

  if [ "$name" = bm01 ]; then
    qemu-img create -q -f qcow2 "$disk" "$size"
    install_vm --print-xml 1 --network "network=lab-provider,model=virtio,mac=$mac:00" \
      --boot "firmware=efi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no,boot0.dev=network,boot1.dev=hd" \
      | virsh define /dev/stdin
    echo "bm01 is defined and switched off. Ironic will power it on."
    return
  fi

  key=$(ssh_key)
  qemu-img create -q -f qcow2 -F qcow2 -b "$DIR/$IMAGE" "$disk" "$size"
  tmp=$(mktemp -d)
  trap 'rm -rf "$tmp"' EXIT
  user_data "$key" > "$tmp/user-data"
  network_config > "$tmp/network-config"
  printf 'instance-id: %s-%s\nlocal-hostname: %s\n' "$name" "$(date +%s)" "$name" > "$tmp/meta-data"
  cloud-localds --network-config="$tmp/network-config" "$seed" "$tmp/user-data" "$tmp/meta-data"
  # Both Debian cloud guests reboot repeatedly with legacy BIOS on this host.
  options=(--boot "firmware=efi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no"
           --network "network=lab-mgmt,model=virtio,mac=$mac:00")
  if [ "$name" = cloud01 ]; then
    options+=(--network "network=lab-provider,model=virtio,mac=$mac:01")
  fi
  install_vm --import --noautoconsole --disk "path=$seed,device=cdrom" "${options[@]}"
  echo "When it has booted: ssh lab@$address"
  echo "After a rebuild, clear the old host key first: ssh-keygen -R $address"
)

delete() {
  if exists; then
    local active owned saved_paths current_paths
    require_ours
    require_attached
    if [ "${1:-}" = rebuild ]; then networks; fi
    active=$(virsh list --name) || die "cannot check active VMs"
    if grep -Fxq -- "$name" <<< "$active"; then
      virsh destroy "$name" >/dev/null || die "cannot stop $name, keeping its definition and disks"
    fi
    virsh undefine "$name" --nvram
    rm -f -- "${owned[@]}"
    return
  fi
  require_no_files
  if [ "${1:-}" = rebuild ]; then networks; fi
}

# Recreating bm01 assigns a new libvirt UUID and breaks Ironic/Redfish registration.
guard_bm01() {
  [ "$name" = bm01 ] || return 0
  if [ "$1" = rebuild ]; then
    die "Cannot rebuild bm01 in one step: recreation assigns a new libvirt UUID. Retire it in Ironic first. See docs/03-ironic.md."
  fi
  local sushy_conf="$HERE/../private/sushy.conf"
  if [ -e "$sushy_conf" ] || [ -L "$sushy_conf" ]; then
    die "$sushy_conf exists. Retire bm01 in Ironic, stop the emulator and move the old allowlist off-path privately before $1 bm01. See docs/03-ironic.md."
  fi
}

main() {
  case "${1:-}" in
    check) check; return ;;
    create | delete | rebuild) ;;
    *) usage; exit 2 ;;
  esac
  [ "$(id -u)" -eq 0 ] || die "run this command with sudo"
  spec "${2:-}"
  guard_bm01 "$1"
  if [ "$1" != delete ]; then preflight; fi
  if [ "$1" != create ]; then delete "$1"; fi
  if [ "$1" != delete ]; then create "$1"; fi
}

# Lets the tests source this file without running a command.
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi
