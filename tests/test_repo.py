import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
MARK = "managed-by: cloud-lab"


class ScriptCase(unittest.TestCase):
    """Runs scripts in a temporary folder with stand-ins for virsh, ssh and similar tools."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "log"
        self.log.touch()

    def tool(self, name, body="exit 0"):
        path = self.bin / name
        path.write_text(f'#!/bin/bash\necho "{name} $*" >> "{self.log}"\n{body}\n')
        path.chmod(0o755)

    def run_bash(self, *args, **env):
        return subprocess.run(["bash", *args], cwd=self.root, text=True, capture_output=True, env={
            **os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}", **env})


class HostScriptTests(ScriptCase):
    def setUp(self):
        super().setUp()
        shutil.copytree(ROOT / "host", self.root / "host")
        self.images = self.root / "images"
        self.images.mkdir()
        script = self.root / "host/lab.sh"
        text = script.read_text()
        for old, new in [("DIR=/var/lib/libvirt/images/cloud-lab", f"DIR={self.images}"),
                         ('[ "$(id -u)" -eq 0 ]', "true")]:
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        script.write_text(text)
        for name in ("virt-install", "qemu-img", "cloud-localds", "curl"):
            self.tool(name)
        self.key = self.root / "key.pub"
        self.key.write_text("ssh-ed25519 AAAA me@host\n")
        self.base = self.images / "debian-13-generic-amd64.qcow2"
        self.base.write_bytes(b"image")

    def virsh(self, description=MARK, disk=None):
        disk = disk or f"{self.images}/cloud01.qcow2"
        self.tool("virsh", f"""case "$1" in
  list) echo cloud01 ;;
  desc) echo "{description}" ;;
  domblklist) printf ' Type Device Target Source\\n----\\n file disk vda {disk}\\n file cdrom sda -\\n' ;;
esac""")

    def lab(self, *args, **env):
        return self.run_bash("host/lab.sh", *args, **{"LAB_SSH_KEY": str(self.key), **env})

    def sourced(self, script, *args, **env):
        return self.run_bash("-c", f". host/lab.sh; {script}", "bash", *args, **env)

    def assert_untouched(self, result):
        self.assertNotEqual(result.returncode, 0)
        self.assertNotRegex(self.log.read_text(), "virsh (destroy|undefine)")
        self.assertTrue((self.images / "cloud01.qcow2").exists())

    def test_unknown_vm_is_refused(self):
        for name in ("", "nas", "../cloud01"):
            with self.subTest(name=name):
                self.assertIn("VM must be", self.lab("delete", name).stderr)

    def test_nested_check_with_only_one_cpu_vendor(self):
        for value, expected in (("1", 0), ("Y", 0), ("0", 1), ("N", 1)):
            with self.subTest(value=value):
                folder = self.root / f"modules-{value}/kvm_amd/parameters"
                folder.mkdir(parents=True)
                (folder / "nested").write_text(value + "\n")
                result = self.sourced("is_nested", KVM_MODULES=str(self.root / f"modules-{value}"))
                self.assertEqual(result.returncode, expected)

    def test_libvirt_unavailable_keeps_disk(self):
        (self.images / "cloud01.qcow2").touch()
        self.tool("virsh", "exit 1")
        for command in ("create", "delete", "rebuild"):
            with self.subTest(command=command):
                result = self.lab(command, "cloud01")
                self.assert_untouched(result)
                self.assertIn("cannot reach libvirt", result.stderr)

    def test_leftover_disk_can_be_cleaned_up(self):
        # A failed create can leave a disk behind without a VM.
        self.tool("virsh")
        for command in ("delete", "rebuild"):
            with self.subTest(command=command):
                (self.images / "cloud01.qcow2").touch()
                self.assertIn("lab.sh delete cloud01", self.lab("create", "cloud01").stderr)
                result = self.lab(command, "cloud01")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse((self.images / "cloud01.qcow2").exists())
        self.assertNotRegex(self.log.read_text(), "virsh (destroy|undefine)")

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
        result = self.lab("rebuild", "cloud01", LAB_SSH_KEY=str(self.root / "missing.pub"))
        self.assert_untouched(result)
        self.assertIn("ssh-keygen", result.stderr)

    def test_own_vm_is_deleted(self):
        (self.images / "cloud01.qcow2").touch()
        self.virsh()
        self.assertEqual(self.lab("delete", "cloud01").returncode, 0)
        self.assertIn("virsh undefine cloud01", self.log.read_text())
        self.assertFalse((self.images / "cloud01.qcow2").exists())

    def test_created_vms_carry_the_mark(self):
        self.tool("virsh")
        for name in ("cloud01", "k8s01", "bm01"):
            result = self.lab("create", name)
            self.assertEqual(result.returncode, 0, result.stderr)
        installs = [line for line in self.log.read_text().splitlines() if line.startswith("virt-install")]
        self.assertEqual(len(installs), 3)
        for line in installs:
            self.assertIn(f"--metadata description={MARK}", line)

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

    def test_bad_image_does_not_replace_running_vm(self):
        self.virsh()
        self.base.unlink()
        (self.images / "cloud01.qcow2").touch()
        self.tool("curl", 'if [ "$1" = -fL ]; then echo bad > "$3"; fi')
        self.assert_untouched(self.lab("rebuild", "cloud01"))
        self.assertFalse(self.base.exists())

    def test_seed_cleanup_after_failure(self):
        self.tool("virsh")
        self.tool("cloud-localds", "exit 1")
        self.key.write_text('ssh-ed25519 AAAA name "with quotes"')
        self.assertEqual(self.sourced("ssh_key", LAB_SSH_KEY=str(self.key)).stdout.strip(), "ssh-ed25519 AAAA")
        tmp = self.root / "tmp"
        tmp.mkdir()
        self.assertNotEqual(self.lab("create", "cloud01", TMPDIR=str(tmp)).returncode, 0)
        self.assertEqual(list(tmp.iterdir()), [])

    def test_cloud_init_values(self):
        key = "ssh-ed25519 AAAA/b+c me&you@host"
        text = self.sourced('user_data cloud01 "$1"', key).stdout
        self.assertIn(f'- "{key}"', text)
        self.assertNotIn("@NAME@", text)
        self.assertIn("prov0", self.sourced("network_config cloud01 10.77.0.11").stdout)
        self.assertNotIn("prov0", self.sourced("network_config k8s01 10.77.0.12").stdout)


class OpenStackTests(ScriptCase):
    def setUp(self):
        super().setUp()
        (self.root / "host").mkdir()
        script = (ROOT / "host/openstack.sh").read_text()
        (self.root / "host/openstack.sh").write_text(script.replace("EUID == 0", "0"))
        self.tool("ssh", """
if [ "$2" = "bash -se" ]; then
  bash -n || exit 1
  exit "${DEPLOY_RC:-0}"
fi
echo 'clouds: {}'
""")
        self.tool("scp")
        self.tool("python3", "mkdir -p .venv/bin && touch .venv/bin/activate")
        self.tool("pip")
        self.tool("sudo", "echo image")
        self.tool("openstack", """
case "$2" in
  list) [ "$1" != "${FAIL_LIST:-}" ] || exit 1
        if [ -f "$1" ]; then cat "$1"; fi ;;
  create) echo "$3" > "$1" ;;
  show) echo active ;;
esac
""")

    def test_retry_finishes_partial_setup_once(self):
        self.assertNotEqual(self.run_bash("host/openstack.sh", FAIL_LIST="network").returncode, 0)
        self.assertFalse((self.root / "network").exists())
        self.assertFalse(list((self.root / "private").glob("debian.*")))
        result = self.run_bash("host/openstack.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        for kind in ("image", "flavor", "network", "subnet"):
            self.assertEqual(self.log.read_text().count(f"openstack {kind} create "), 1)

    def test_failed_deploy_stops_before_cli(self):
        self.assertNotEqual(self.run_bash("host/openstack.sh", DEPLOY_RC="1").returncode, 0)
        self.assertNotIn("openstack ", self.log.read_text())


class RepoTests(unittest.TestCase):
    def test_relative_links_exist(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
            for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((page.parent / link).exists(), f"{page.name} links to missing {link}")
