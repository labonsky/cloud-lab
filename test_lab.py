import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

from tenant import boot

ROOT = Path(__file__).resolve().parent
MARK = "managed-by: cloud-lab"


def nova(status, console=""):
    return lambda args, **_: Mock(stdout=status if args[1] == "server" else console)


class BootTests(unittest.TestCase):
    def test_marker_on_its_own_line(self):
        self.assertGreaterEqual(boot.verify("id", run=nova("ACTIVE", "x\r\nLAB_DEBIAN_READY\r\n")), 0)

    def test_marker_after_login_prompt(self):
        self.assertTrue(boot.booted("debian13-test login: LAB_DEBIAN_READY\n"))

    def test_active_without_marker_fails(self):
        self.assertFalse(boot.booted("failed to run: echo LAB_DEBIAN_READY > /dev/console"))
        self.assertFalse(boot.booted("failed to run: echo LAB_DEBIAN_READY"))
        with self.assertRaises(TimeoutError):
            boot.verify("id", seconds=0.05, run=nova("ACTIVE", "debian13-test login:"))

    def test_nova_error(self):
        with self.assertRaises(RuntimeError):
            boot.verify("id", run=nova("ERROR"))

    def test_terraform_prints_the_same_marker(self):
        self.assertIn(f'printf "\\n{boot.MARKER}\\n"', (ROOT / "tenant/main.tf").read_text())


class HostScriptTests(unittest.TestCase):
    """Runs lab.sh in a temporary folder with stand-ins for virsh and similar tools."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / "bin"
        self.images = self.root / "images"
        self.key = self.root / ".ssh/id_ed25519.pub"
        for folder in (self.bin, self.images, self.key.parent):
            folder.mkdir()
        self.log = self.root / "log"
        self.log.touch()
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f",
                        str(self.key.with_suffix(""))], check=True)
        self.base = self.images / "debian-13-generic-amd64.qcow2"
        self.base.write_bytes(b"image")
        shutil.copytree(ROOT / "host", self.root / "host")
        script = self.root / "host/lab.sh"
        text = script.read_text()
        for old, new in [("DIR=/var/lib/libvirt/images/cloud-lab", f"DIR={self.images}"),
                         ("/sys/module/", f"{self.root}/module/"),
                         ('[ "$(id -u)" -eq 0 ]', "true")]:
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        script.write_text(text)
        for name in ("virt-install", "qemu-img", "cloud-localds", "curl"):
            self.tool(name)
        self.tool("getent", f"echo user:x:1000:1000::{self.root}:/bin/bash")

    def tool(self, name, body="exit 0"):
        path = self.bin / name
        path.write_text(f'#!/bin/bash\necho "{name} $*" >> "{self.log}"\n{body}\n')
        path.chmod(0o755)

    def bash(self, *args, **env):
        return subprocess.run(["bash", *args], cwd=self.root, text=True, capture_output=True,
                              env={**os.environ, **env, "PATH": f"{self.bin}:{os.environ['PATH']}"})

    def lab(self, *args):
        return self.bash("host/lab.sh", *args)

    def sourced(self, script, *args):
        return self.bash("-c", f". host/lab.sh; {script}", "bash", *args)

    def virsh(self, description=MARK, disk=None):
        disk = disk or f"{self.images}/cloud01.qcow2"
        self.tool("virsh", f"""case "$1" in
  list) echo cloud01 ;;
  desc) echo "{description}" ;;
  domblklist) printf ' Type Device Target Source\\n----\\n file disk vda {disk}\\n file cdrom sda -\\n' ;;
esac""")

    def assert_untouched(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotRegex(self.log.read_text(), "virsh (destroy|undefine)")
        self.assertTrue((self.images / "cloud01.qcow2").exists())

    def test_unknown_vm_is_refused(self):
        for name in ("", "nas", "../cloud01"):
            with self.subTest(name=name):
                self.assertIn("VM must be", self.lab("delete", name).stderr)

    def test_nested_check(self):
        for value, expected in (("1", 0), ("Y", 0), ("0", 1), ("N", 1)):
            with self.subTest(value=value):
                folder = self.root / "module/kvm_amd/parameters"
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "nested").write_text(value + "\n")
                self.assertEqual(self.sourced("is_nested").returncode, expected)

    def test_route_check(self):
        self.tool("ip", "exit 1")
        self.assertNotEqual(self.sourced("subnets_free").returncode, 0)
        for route, expected in (("default via 192.168.1.1 dev eth0", 0),
                                ("10.77.0.0/24 dev virbr-lab", 0),
                                ("10.77.0.0/24 dev virbr-lab2", 1),
                                ("10.78.0.10 dev eth0", 1),
                                ("10.0.0.0/8 dev eth0", 1)):
            with self.subTest(route=route):
                self.tool("ip", f'echo "{route}"')
                self.assertEqual(self.sourced("subnets_free").returncode, expected)

    def test_libvirt_unavailable_keeps_disk(self):
        (self.images / "cloud01.qcow2").touch()
        self.tool("virsh", "exit 1")
        for command in ("create", "delete", "rebuild"):
            with self.subTest(command=command):
                result = self.lab(command, "cloud01")
                self.assert_untouched(result)
                self.assertIn("cannot reach libvirt", result.stderr)

    def test_unmanaged_files_block_create_delete_and_rebuild(self):
        self.tool("virsh")
        broken_target = str(self.root / "missing")
        for filename in ("cloud01.qcow2", "cloud01-seed.iso"):
            path = self.images / filename
            for kind in ("nonempty", "empty", "broken_symlink"):
                if kind == "nonempty":
                    path.write_bytes(b"keep")
                elif kind == "empty":
                    path.write_bytes(b"")
                else:
                    path.symlink_to(broken_target)
                try:
                    for command in ("create", "delete", "rebuild"):
                        with self.subTest(file=filename, kind=kind, command=command):
                            self.log.write_text("")
                            result = self.lab(command, "cloud01")
                            self.assertNotEqual(result.returncode, 0)
                            self.assertIn(str(path), result.stderr)
                            self.assertNotRegex(result.stderr.lower(), r"\b(rm|delete|remove)\b")
                            self.assertNotRegex(
                                self.log.read_text(),
                                "virsh (destroy|undefine|net-define|net-start)|qemu-img create|cloud-localds|virt-install",
                            )
                            if kind == "broken_symlink":
                                self.assertTrue(path.is_symlink())
                                self.assertEqual(os.readlink(path), broken_target)
                            elif kind == "nonempty":
                                self.assertEqual(path.read_bytes(), b"keep")
                            else:
                                self.assertTrue(path.exists())
                                self.assertEqual(path.read_bytes(), b"")
                finally:
                    path.unlink()

    def test_clean_delete_is_idempotent_and_allows_creation(self):
        self.tool("virsh")
        for _ in range(2):
            result = self.lab("delete", "cloud01")
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotRegex(self.log.read_text(), "virsh (destroy|undefine)")
        result = self.lab("create", "cloud01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("qemu-img create", self.log.read_text())
        self.assertIn("cloud-localds", self.log.read_text())
        self.assertIn("virt-install --name cloud01", self.log.read_text())

    def test_foreign_vm_is_never_deleted(self):
        (self.images / "cloud01.qcow2").touch()
        for case in ({"description": "No description for domain: cloud01"}, {"disk": "/srv/other/cloud01.qcow2"}):
            for command in ("delete", "rebuild"):
                with self.subTest(command=command, **case):
                    self.virsh(**case)
                    self.assert_untouched(self.lab(command, "cloud01"))

    def test_rebuild_without_ssh_key_keeps_the_vm(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        self.key.unlink()
        result = self.lab("rebuild", "cloud01")
        self.assert_untouched(result)
        self.assertIn("ssh-keygen", result.stderr)

    def test_bad_key_or_missing_template_prevents_rebuild(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        valid = self.key.read_text()
        self.key.write_text("ssh-ed25519 broken\n")
        self.assert_untouched(self.lab("rebuild", "cloud01"))
        self.key.write_text(valid)
        (self.root / "host/user-data.yaml").unlink()
        self.assert_untouched(self.lab("rebuild", "cloud01"))

    def test_live_foreign_disk_prevents_delete(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        tool = self.bin / "virsh"
        tool.write_text(tool.read_text().replace("domblklist)", """domblklist)
    if [[ $* != *--inactive* ]]; then
      printf 'header\\n----\\n file disk vdb /foreign\\n'
      exit
    fi"""))
        self.assert_untouched(self.lab("delete", "cloud01"))

    def test_network_failure_prevents_rebuild(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        tool = self.bin / "virsh"
        tool.write_text(tool.read_text().replace("esac", "  net-start) exit 1 ;;\nesac"))
        self.assert_untouched(self.lab("rebuild", "cloud01"))

    def test_failed_network_listing_cannot_redefine_networks(self):
        self.tool("virsh", 'if [[ $1 == net-list ]]; then exit 1; fi')
        self.assertNotEqual(self.lab("create", "cloud01").returncode, 0)
        self.assertNotIn("virsh net-define", self.log.read_text())

    def test_failed_destroy_keeps_vm_and_disk(self):
        disk = self.images / "cloud01.qcow2"
        disk.touch()
        self.virsh()
        virsh = self.bin / "virsh"
        virsh.write_text(virsh.read_text().replace("esac", "  destroy) exit 1 ;;\nesac"))
        for command in ("delete", "rebuild"):
            self.assertNotEqual(self.lab(command, "cloud01").returncode, 0)
            self.assertNotIn("virsh undefine", self.log.read_text())
            self.assertTrue(disk.exists())

    def test_stopped_vm_needs_no_destroy(self):
        self.virsh()
        virsh = self.bin / "virsh"
        virsh.write_text(virsh.read_text().replace("list) echo cloud01", 'list) if [ "$2" = --all ]; then echo cloud01; fi'))
        self.assertEqual(self.lab("delete", "cloud01").returncode, 0)
        self.assertNotIn("virsh destroy", self.log.read_text())
        self.assertIn("virsh undefine cloud01", self.log.read_text())

    def test_own_vm_is_deleted(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        self.assertEqual(self.lab("delete", "cloud01").returncode, 0)
        self.assertIn("virsh undefine cloud01", self.log.read_text())
        # Every check must use the same saved and current lists.
        self.assertEqual(self.log.read_text().count("virsh domblklist"), 2)
        self.assertFalse((self.images / "cloud01.qcow2").exists())

    def test_delete_needs_each_file_on_both_disk_lists(self):
        header = " Type Device Target Source\n----\n"
        empty_cd = " file cdrom sda -\n"
        for name in ("cloud01", "k8s01", "bm01"):
            disk, seed = self.images / f"{name}.qcow2", self.images / f"{name}-seed.iso"
            vda = header + f" file disk vda {disk}\n"
            both = vda + f" file cdrom sda {seed}\n"
            self.tool("virsh", f"""case "$1" in
  list) echo {name} ;;
  desc) echo "{MARK}" ;;
  domblklist) if [[ $* == *--inactive* ]]; then cat saved; else cat current; fi ;;
esac""")
            for case, saved, current, seed_kind, allowed in (
                    ("no disk listed", header, header, None, False),
                    ("disk only saved", vda, header, None, False),
                    ("disk only current", header, vda, None, False),
                    ("saved lookup fails", None, vda, None, False),
                    ("current lookup fails", vda, None, None, False),
                    ("partial row", vda + " file cdrom sda\n", vda, None, False),
                    ("stray seed", vda + empty_cd, vda + empty_cd, "file", False),
                    ("stray seed symlink", vda, vda, "symlink", False),
                    ("seed only saved", both, vda, "file", False),
                    ("seed only current", vda, both, "file", False),
                    ("empty CD", vda + empty_cd, vda + empty_cd, None, True),
                    ("attached seed", both, both, "file", name != "bm01")):
                for command in ("delete",) if allowed else ("delete", "rebuild"):
                    with self.subTest(name=name, case=case, command=command):
                        self.log.write_text("")
                        disk.write_bytes(b"disk")
                        seed.unlink(missing_ok=True)
                        if seed_kind == "file":
                            seed.write_bytes(b"seed")
                        elif seed_kind == "symlink":
                            seed.symlink_to(self.root / "missing")
                        for filename, text in (("saved", saved), ("current", current)):
                            (self.root / filename).unlink(missing_ok=True)
                            if text is not None:
                                (self.root / filename).write_text(text)
                        result = self.lab(command, name)
                        if allowed:
                            self.assertEqual(result.returncode, 0, result.stderr)
                            self.assertFalse(disk.exists() or seed.exists())
                            continue
                        self.assertNotEqual(result.returncode, 0)
                        self.assertNotRegex(self.log.read_text(), "virsh (destroy|undefine|net-)")
                        self.assertEqual(disk.read_bytes(), b"disk")
                        if seed_kind == "file":
                            self.assertEqual(seed.read_bytes(), b"seed")
                        self.assertEqual(seed.is_symlink(), seed_kind == "symlink")
            # A leftover overlay would block the next guest's preflight.
            disk.unlink(missing_ok=True)
            seed.unlink(missing_ok=True)

    def test_created_vms_carry_the_mark_and_use_uefi(self):
        self.tool("virsh")
        for name in ("cloud01", "k8s01", "bm01"):
            result = self.lab("create", name)
            self.assertEqual(result.returncode, 0, result.stderr)
        installs = [line for line in self.log.read_text().splitlines() if line.startswith("virt-install")]
        self.assertEqual(len(installs), 3)
        for line in installs:
            self.assertIn(f"--metadata description={MARK}", line)
            self.assertIn("--boot firmware=efi,firmware.feature0.name=secure-boot,firmware.feature0.enabled=no", line)

    def test_cached_image_and_checksum(self):
        self.tool("virsh")
        self.base.write_bytes(b"")
        self.tool("curl", """if [ "$1" = -fL ]; then
  printf image > "$3"
else
  printf image | sha512sum | sed 's/  -$/ *debian-13-generic-amd64.qcow2/'
fi""")
        result = self.lab("create", "cloud01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.base.read_bytes(), b"image")

    def test_unreadable_cache_stops_rebuild(self):
        self.virsh()
        (self.images / "cloud01.qcow2").touch()
        self.tool("qemu-img", "exit 1")
        self.assert_untouched(self.lab("rebuild", "cloud01"))

    def test_missing_base_preserves_both_overlays(self):
        self.virsh()
        self.base.unlink()
        for guest, action in (("cloud01", "rebuild"), ("k8s01", "create")):
            with self.subTest(guest=guest):
                disk = self.images / f"{guest}.qcow2"
                disk.write_bytes(b"overlay")
                result = self.lab(action, "cloud01")
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Restore the original", result.stderr)
                self.assertEqual(disk.read_bytes(), b"overlay")
                self.assertNotRegex(self.log.read_text(), "curl |virsh (destroy|undefine)")
                disk.unlink()
                self.base.touch()  # Also protect an empty base.

    def test_bad_checksum_rejects_first_download(self):
        self.tool("virsh")
        self.base.unlink()
        self.tool("curl", 'if [ "$1" = -fL ]; then echo bad > "$3"; fi')
        result = self.lab("create", "cloud01")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("image checksum does not match", result.stderr)
        self.assertFalse(self.base.exists())

    def test_seed_cleanup_after_failure(self):
        self.tool("virsh")
        self.tool("cloud-localds", "exit 1")
        key = " ".join(self.key.read_text().split()[:2])
        self.key.write_text(key + ' name "with quotes"')
        self.assertEqual(self.sourced("ssh_key").stdout.strip(), key)
        tmp = self.root / "tmp"
        tmp.mkdir()
        self.assertNotEqual(self.bash("host/lab.sh", "create", "cloud01", TMPDIR=str(tmp)).returncode, 0)
        self.assertEqual(list(tmp.iterdir()), [])

    def test_cloud_init_values(self):
        key = "ssh-ed25519 AAAA/b+c me&you@host"
        text = self.sourced('spec cloud01; user_data "$1"', key).stdout
        self.assertIn(f'- "{key}"', text)
        self.assertNotIn("@NAME@", text)
        self.assertIn("prov0", self.sourced("spec cloud01; network_config").stdout)
        self.assertNotIn("prov0", self.sourced("spec k8s01; network_config").stdout)

    def mock_deploy(self):
        script = (ROOT / "host/openstack.sh").read_text()
        for old, new in [("EUID == 0", "0"), ("/var/lib/libvirt/images/cloud-lab", str(self.images))]:
            self.assertEqual(script.count(old), 1)
            script = script.replace(old, new)
        (self.root / "host/openstack.sh").write_text(script)
        self.tool("ssh", """
if [[ $2 == "bash -se"* ]]; then
  bash -n || exit 1
  exit "${DEPLOY_RC:-0}"
fi
echo 'clouds: {}'
exit "${PROFILE_RC:-0}"
""")
        self.tool("scp")
        self.tool("python3", "mkdir -p .venv/bin && touch .venv/bin/activate")
        self.tool("pip")
        self.tool("sudo", "echo image")
        self.tool("openstack", """
case "$2" in
  list) [ "$1" != "${FAIL_LIST:-}" ] || exit 1
        if [ -f "$1" ]; then cat "$1"; fi ;;
  create) case "$1" in
            network|subnet) echo "$1-id" | tee "$1" ;;
            *) echo "$3" > "$1" ;;
          esac ;;
  show) case "${!#}" in
          network_id) echo "${SUBNET_OWNER:-network-id}" ;;
          cidr) echo "${SUBNET_CIDR:-192.168.236.0/24}" ;;
          *) echo "${IMAGE_STATUS:-active}"; exit "${SHOW_RC:-0}" ;;
        esac ;;
esac
""")

    def test_retry_finishes_partial_setup_once(self):
        self.mock_deploy()
        self.assertNotEqual(self.bash("host/openstack.sh", FAIL_LIST="network").returncode, 0)
        self.assertFalse((self.root / "network").exists())
        self.assertFalse(list((self.root / "private").glob("debian.*")))
        for _ in range(2):
            result = self.bash("host/openstack.sh")
            self.assertEqual(result.returncode, 0, result.stderr)
        for kind in ("image", "flavor", "network", "subnet"):
            self.assertEqual(self.log.read_text().count(f"openstack {kind} create "), 1)
        self.assertIn("openstack subnet create first-subnet --network network-id ", self.log.read_text())

    def test_conflicting_first_network_is_left_alone(self):
        self.mock_deploy()
        for case, network, subnet, env in (
                ("duplicate network", "a\nb\n", "", {}),
                ("duplicate subnet", "", "a\nb\n", {}),
                ("orphan subnet", "", "subnet-id\n", {}),
                ("other network", "network-id\n", "subnet-id\n", {"SUBNET_OWNER": "other"}),
                ("other range", "network-id\n", "subnet-id\n", {"SUBNET_CIDR": "10.0.0.0/24"}),
                ("failed subnet query", "", "", {"FAIL_LIST": "subnet"})):
            with self.subTest(case=case):
                self.log.write_text("")
                (self.root / "network").write_text(network)
                (self.root / "subnet").write_text(subnet)
                self.assertNotEqual(self.bash("host/openstack.sh", **env).returncode, 0)
                self.assertIn("openstack network list", self.log.read_text())
                self.assertNotRegex(self.log.read_text(), "openstack (network|subnet) (create|delete|set)")

    def test_first_subnet_is_checked_after_creation(self):
        self.mock_deploy()
        result = self.bash("host/openstack.sh", SUBNET_CIDR="10.0.0.0/24")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("openstack subnet create", self.log.read_text())
        self.assertNotIn("Ready for Horizon", result.stdout)

    def test_image_upload_without_sudo_when_readable(self):
        self.mock_deploy()
        self.assertEqual(self.bash("host/openstack.sh").returncode, 0)
        self.assertNotIn("\nsudo ", self.log.read_text())
        self.assertIn(f"--file {self.base}", self.log.read_text())

    def test_incomplete_image_explains_the_fix(self):
        self.mock_deploy()
        result = self.bash("host/openstack.sh", IMAGE_STATUS="queued")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("queued", result.stderr)

    def test_failed_image_query_does_not_suggest_deletion(self):
        self.mock_deploy()
        result = self.bash("host/openstack.sh", SHOW_RC="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("image delete", result.stderr)

    def test_interrupted_profile_transfer_keeps_old_credentials(self):
        self.mock_deploy()
        profile = self.root / "private/clouds.yaml"
        profile.parent.mkdir()
        profile.write_text("original")
        self.assertNotEqual(self.bash("host/openstack.sh", PROFILE_RC="1").returncode, 0)
        self.assertEqual(profile.read_text(), "original")
        self.assertEqual(list(profile.parent.iterdir()), [profile])

    def test_galaxy_outage_uses_bundled_collections_only_on_request(self):
        script = (ROOT / "host/openstack.sh").read_text()
        deps = script.split("share=~/kolla/share/kolla-ansible\n")[1].split("# Reuse credentials")[0]
        self.tool("kolla-ansible", "exit 9")
        self.tool("ansible-galaxy")
        self.tool("pip")
        self.tool("ansible-doc", '[[ $ANSIBLE_COLLECTIONS_PATH == "$HOME/kolla-collections:"* ]]')
        self.assertEqual(self.bash("-ec", deps).returncode, 9)
        fallback = self.bash("-ec", deps, "bash", "--bundled-collections")
        self.assertEqual(fallback.returncode, 0, fallback.stderr)
        self.assertIn("ansible==12.3.0", self.log.read_text())
        self.assertIn("ansible-galaxy collection install --no-deps", self.log.read_text())

    def test_first_boot_warnings_do_not_stop_setup(self):
        script = (ROOT / "host/openstack.sh").read_text()
        guest = script.split("<<'GUEST'\n")[1].split("\nGUEST")[0]
        self.assertEqual(guest.count("[ ! -c /dev/kvm ]"), 1)
        guest = guest.replace("[ ! -c /dev/kvm ]", "false")
        self.tool("hostname", "echo cloud01")
        self.tool("ip")
        self.tool("sudo", "exit 9")   # Stop at the first install step.
        for code, continues, message in ((0, True, ""), (2, True, "warnings"), (1, False, "First boot failed"),
                                          (124, False, "Still waiting")):
            with self.subTest(code=code):
                self.log.write_text("")
                self.tool("cloud-init", f"exit {code}")
                result = self.bash("-ec", guest, HOME=str(self.root))
                self.assertEqual("sudo apt-get" in self.log.read_text(), continues)
                self.assertIn(message, result.stderr)

    def test_failed_deploy_stops_before_cli(self):
        self.mock_deploy()
        self.assertNotEqual(self.bash("host/openstack.sh", DEPLOY_RC="1").returncode, 0)
        self.assertNotIn("openstack ", self.log.read_text())

    def test_failed_virsh_desc_with_matching_mark_keeps_vm(self):
        (self.images / "cloud01.qcow2").touch()
        for rc in (1, 124):
            self.tool("virsh", f"""case "$1" in
  list) echo cloud01 ;;
  desc) echo "{MARK}"; exit {rc} ;;
  domblklist) printf ' Type Device Target Source\\n----\\n file disk vda {self.images}/cloud01.qcow2\\n' ;;
esac""")
            for command in ("delete", "rebuild"):
                with self.subTest(rc=rc, command=command):
                    self.log.write_text("")
                    result = self.lab(command, "cloud01")
                    self.assert_untouched(result)
                    self.assertIn("cannot check cloud01 description", result.stderr)

    def test_failed_hostname_with_matching_output_stops_openstack_setup(self):
        script = (ROOT / "host/openstack.sh").read_text()
        guest = script.split("<<'GUEST'\n")[1].split("\nGUEST")[0]
        self.assertEqual(guest.count("[ ! -c /dev/kvm ]"), 1)
        guest = guest.replace("[ ! -c /dev/kvm ]", "false")
        self.tool("cloud-init")
        self.tool("ip")
        self.tool("sudo", "exit 9")
        for rc in (1, 124):
            with self.subTest(rc=rc):
                self.log.write_text("")
                self.tool("hostname", f"echo cloud01; exit {rc}")
                result = self.bash("-ec", guest, HOME=str(self.root))
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("Expected cloud01", result.stderr)
                self.assertNotIn("sudo apt-get", self.log.read_text())

    def test_bm01_rebuild_refused_without_mutation(self):
        disk = self.images / "bm01.qcow2"
        disk.write_bytes(b"keep")
        self.tool("virsh", f"""case "$1" in
  list) echo bm01 ;;
  desc) echo "{MARK}" ;;
  domblklist) printf ' Type Device Target Source\\n----\\n file disk vda {disk}\\n' ;;
esac""")
        result = self.lab("rebuild", "bm01")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Cannot rebuild bm01", result.stderr)
        self.assertEqual(self.log.read_text(), "")
        self.assertEqual(disk.read_bytes(), b"keep")

    def test_bm01_create_and_delete_guarded_by_sushy_conf(self):
        disk = self.images / "bm01.qcow2"
        conf = self.root / "private/sushy.conf"
        conf.parent.mkdir()
        broken_target = str(self.root / "missing-sushy.conf")
        self.tool("virsh", f"""case "$1" in
  list) if [ "$2" = --all ]; then echo bm01; fi ;;
  desc) echo "{MARK}" ;;
  domblklist) printf ' Type Device Target Source\\n----\\n file disk vda {disk}\\n' ;;
esac""")
        for kind in ("regular", "empty", "broken_symlink"):
            disk.write_bytes(b"keep")
            if kind == "regular":
                conf.write_text("SUSHY_EMULATOR_ALLOWED_INSTANCES = ['id']\n")
            elif kind == "empty":
                conf.write_text("")
            else:
                conf.symlink_to(broken_target)
            try:
                for command in ("create", "delete"):
                    with self.subTest(kind=kind, command=command):
                        self.log.write_text("")
                        result = self.lab(command, "bm01")
                        self.assertNotEqual(result.returncode, 0)
                        self.assertIn("sushy.conf", result.stderr)
                        self.assertEqual(self.log.read_text(), "")
                        self.assertEqual(disk.read_bytes(), b"keep")
                        if kind == "broken_symlink":
                            self.assertTrue(conf.is_symlink())
                            self.assertEqual(os.readlink(conf), broken_target)
            finally:
                conf.unlink()
        self.log.write_text("")
        result = self.lab("delete", "bm01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("virsh undefine bm01", self.log.read_text())
        self.assertFalse(disk.exists())
        self.tool("virsh")
        result = self.lab("create", "bm01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("virt-install --name bm01", self.log.read_text())


class RepoTests(unittest.TestCase):
    def test_kolla_persists_sysctls_at_boot(self):
        config = (ROOT / "kolla/globals.d/10-base.yml").read_text()
        self.assertIn("kolla_sysctl_conf_path: /etc/sysctl.d/90-kolla.conf", config.splitlines())

    def test_lab_prechecks_allow_kolla_test_images(self):
        script = (ROOT / "host/openstack.sh").read_text()
        self.assertIn("kolla-ansible prechecks -i ./all-in-one --use-test-images", script.splitlines())

    def test_kolla_uses_system_python_for_host_modules(self):
        config = (ROOT / "kolla/globals.d/10-base.yml").read_text()
        self.assertIn("ansible_python_interpreter: /usr/bin/python3", config.splitlines())

    def test_relative_links_exist(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
            for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((page.parent / link).exists(), f"{page.name} links to missing {link}")
