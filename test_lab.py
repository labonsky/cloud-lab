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
        self.key.write_text("ssh-ed25519 AAAA me@host\n")
        (self.images / "debian-13-generic-amd64.qcow2").touch()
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

    def bash(self, *args):
        return subprocess.run(["bash", *args], cwd=self.root, text=True, capture_output=True,
                              env={**os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}"})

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

    def test_nested_check_with_only_one_cpu_vendor(self):
        for value, expected in (("1", 0), ("Y", 0), ("0", 1), ("N", 1)):
            with self.subTest(value=value):
                folder = self.root / "module/kvm_amd/parameters"
                folder.mkdir(parents=True, exist_ok=True)
                (folder / "nested").write_text(value + "\n")
                self.assertEqual(self.sourced("is_nested").returncode, expected)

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
        self.key.unlink()
        result = self.lab("rebuild", "cloud01")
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

    def test_cloud_init_values(self):
        key = "ssh-ed25519 AAAA/b+c me&you@host"
        text = self.sourced('spec cloud01; user_data "$1"', key).stdout
        self.assertIn(f'- "{key}"', text)
        self.assertNotIn("@NAME@", text)
        self.assertIn("prov0", self.sourced("spec cloud01; network_config").stdout)
        self.assertNotIn("prov0", self.sourced("spec k8s01; network_config").stdout)


class RepoTests(unittest.TestCase):
    def test_relative_links_exist(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
            for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((page.parent / link).exists(), f"{page.name} links to missing {link}")
