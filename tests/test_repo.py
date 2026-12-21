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
        for name in ("virt-install", "qemu-img", "cloud-localds", "nft", "curl"):
            self.tool(name)
        self.key = self.root / "key.pub"
        self.key.write_text("ssh-ed25519 AAAA me@host\n")
        (self.images / "debian-13-generic-amd64.qcow2").touch()

    def virsh(self, description=MARK, disk=None):
        disk = disk or f"{self.images}/cloud01.qcow2"
        self.tool("virsh", f"""case "$1" in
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
        self.tool("virsh", '[ "$1" != dominfo ]')
        for name in ("cloud01", "k8s01", "bm01"):
            result = self.lab("create", name)
            self.assertEqual(result.returncode, 0, result.stderr)
        installs = [line for line in self.log.read_text().splitlines() if line.startswith("virt-install")]
        self.assertEqual(len(installs), 3)
        for line in installs:
            self.assertIn(f"--metadata description={MARK}", line)

    def test_cloud_init_values(self):
        key = "ssh-ed25519 AAAA/b+c me&you@host"
        text = self.sourced('user_data cloud01 "$1"', key).stdout
        self.assertIn(f'- "{key}"', text)
        self.assertNotIn("@NAME@", text)
        self.assertIn("prov0", self.sourced("network_config cloud01 10.77.0.11").stdout)
        self.assertNotIn("prov0", self.sourced("network_config k8s01 10.77.0.12").stdout)


class ReleaseTests(ScriptCase):
    def setUp(self):
        super().setUp()
        shutil.copytree(ROOT / "k8s", self.root / "k8s")
        self.private = self.root / "private"
        self.git = {f"GIT_{who}_{what}": "test@example.org" for who in ("AUTHOR", "COMMITTER")
                    for what in ("NAME", "EMAIL")}
        self.sh("git init -q -b main . && git commit -q --allow-empty -m start")

    def sh(self, command):
        result = self.run_bash("-c", command, **self.git)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip()

    def registry(self, letter):
        self.tool("ssh", f"""case "$2" in
  *"{{{{.Image}}}}"*) echo sha256:abc ;;
  *"index .RepoDigests"*) echo quay.io/kolla/glance-api@sha256:base ;;
  *"range .RepoDigests"*) echo 10.77.0.12:5000/glance-api@sha256:{letter * 64} ;;
  *"docker build"*) cat >/dev/null ;;
esac""")

    def release(self, *args):
        return self.run_bash("k8s/release.sh", *args, **self.git)

    def promote(self, name):
        return self.run_bash("k8s/promote.sh", name, **self.git)

    def test_release_is_recorded_with_its_digest_and_patch(self):
        self.registry("a")
        result = self.release("r1", "urllib3==2.6.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "10.77.0.12:5000/glance-api@sha256:" + "a" * 64)
        self.assertIn("--build-arg RELEASE=r1", self.log.read_text())
        self.assertIn("--build-arg PATCH=urllib3==2.6.0", self.log.read_text())
        self.assertIn("patch=urllib3==2.6.0", (self.private / "releases.txt").read_text())

    def test_same_name_or_same_digest_is_refused(self):
        self.registry("a")
        self.assertEqual(self.release("r1").returncode, 0)
        self.assertIn("never rebuilt", self.release("r1").stderr)
        self.assertIn("identical to an earlier release", self.release("r2").stderr)

    def test_unsafe_arguments_are_refused(self):
        self.registry("a")
        for args in ((), ("latest",), ("r1; id",), ("r1", "x==1; id"), ("r1", "x")):
            with self.subTest(args=args):
                self.assertNotEqual(self.release(*args).returncode, 0)
        self.assertEqual(self.log.read_text(), "")

    def test_promote_and_go_back_through_git(self):
        self.private.mkdir()
        (self.private / "releases.txt").write_text("".join(
            f"r{n} 10.77.0.12:5000/glance-api@sha256:{str(n) * 64} base=x\n" for n in (1, 2, 11)))
        self.sh("git init -q --bare -b main remote.git && git clone -q remote.git private/deploy")
        self.assertIn("not in", self.promote("r3").stderr)
        for name in ("r1", "r2"):
            result = self.promote(name)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("already the deployed", self.promote("r2").stderr)
        deployed = "git -C remote.git show main:kustomization.yaml"
        self.assertIn("digest: sha256:" + "2" * 64, self.sh(deployed))
        self.sh("git -C private/deploy revert --no-edit HEAD && git -C private/deploy push -q origin HEAD:main")
        self.assertIn("digest: sha256:" + "1" * 64, self.sh(deployed))
        self.assertNotIn("assword", self.sh("git -C remote.git log -p main"))

    def test_config_changes_only_the_glance_address(self):
        self.tool("ssh", """case "$2" in
  *config.json) echo '{}' ;;
  *glance-api.conf) printf 'worker_self_reference_url = http://10.77.0.11:9292\\nmemcached_servers = 10.77.0.11:11211\\n' ;;
  *uwsgi.ini) echo 'http = 10.77.0.11:9292' ;;
esac""")
        self.assertEqual(self.run_bash("k8s/config.sh").returncode, 0)
        out = self.private / "glance-config"
        self.assertIn("http://10.77.0.12:9292", (out / "glance-api.conf").read_text())
        self.assertIn("10.77.0.11:11211", (out / "glance-api.conf").read_text())
        self.assertIn("http = 0.0.0.0:9292", (out / "glance-api-uwsgi.ini").read_text())
        self.assertEqual(out.stat().st_mode & 0o077, 0)


class RepoTests(unittest.TestCase):
    def test_every_release_changes_the_image(self):
        # Without this layer, two releases of the same commit are the same image.
        self.assertIn('echo "$RELEASE" > /etc/lab-release', (ROOT / "k8s/Dockerfile").read_text())

    def test_relative_links_exist(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
            for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((page.parent / link).exists(), f"{page.name} links to missing {link}")
