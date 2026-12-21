from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent


def bash(script, *args):
    return subprocess.run(["bash", "-c", script, "bash", *args], cwd=ROOT, text=True, capture_output=True)


class HostScriptTests(unittest.TestCase):
    def test_unknown_vm_is_refused(self):
        for name in ("", "nas", "../cloud01"):
            with self.subTest(name=name):
                result = bash('. host/lab.sh; spec "$1"', name)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("VM must be", result.stderr)

    def test_cloud_init_values(self):
        key = "ssh-ed25519 AAAA/b+c me&you@host"
        result = bash('. host/lab.sh; user_data cloud01 "$1"', key)
        self.assertIn(f'- "{key}"', result.stdout)
        self.assertNotIn("@NAME@", result.stdout)
        self.assertIn("prov0", bash(". host/lab.sh; network_config cloud01 10.77.0.11").stdout)
        self.assertNotIn("prov0", bash(". host/lab.sh; network_config k8s01 10.77.0.12").stdout)


class RenderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        shutil.copytree(ROOT / "k8s", self.root / "k8s")
        self.config = self.root / "source"
        self.config.mkdir()
        (self.config / "config.json").write_text("{}")
        (self.config / "glance-api.conf").write_text(
            "worker_self_reference_url = http://10.77.0.11:9292\nmemcached_servers = 10.77.0.11:11211\n")
        (self.config / "glance-api-uwsgi.ini").write_text("[uwsgi]\nhttp = 10.77.0.11:9292\n")

    def render(self, image):
        return subprocess.run(["bash", "k8s/render.sh", image], cwd=self.root, text=True, capture_output=True,
                              env={"PATH": "/usr/bin:/bin", "CONFIG_DIR": str(self.config)})

    def test_adapts_only_the_glance_address(self):
        digest = "sha256:" + "a" * 64
        self.assertEqual(self.render(f"10.77.0.12:5000/glance-api@{digest}").returncode, 0)
        out = self.root / "private/glance"
        conf = (out / "config/glance-api.conf").read_text()
        self.assertIn("http://10.77.0.12:9292", conf)
        self.assertIn("10.77.0.11:11211", conf)
        self.assertIn("http = 0.0.0.0:9292", (out / "config/glance-api-uwsgi.ini").read_text())
        self.assertIn(f"digest: {digest}", (out / "kustomization.yaml").read_text())
        self.assertEqual((out / "config").stat().st_mode & 0o077, 0)

    def test_tags_are_refused(self):
        self.assertEqual(self.render("10.77.0.12:5000/glance-api:latest").returncode, 2)


class DocsTests(unittest.TestCase):
    def test_relative_links_exist(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("docs/*.md")]:
            for link in re.findall(r"\]\(([^)#]+)[^)]*\)", page.read_text()):
                if not link.startswith("http"):
                    self.assertTrue((page.parent / link).exists(), f"{page.name} links to missing {link}")
