"""Pass only when Nova reports ACTIVE and the guest's console shows our marker."""
import argparse
import subprocess
import time
import uuid

MARKER = "LAB_DEBIAN_READY"


def booted(console):
    # The serial login prompt can share a line with the marker: "vm login: LAB_DEBIAN_READY"
    return any(line.strip() in (MARKER, f"debian13-test login: {MARKER}") for line in console.splitlines())


def verify(server, seconds=300, run=subprocess.run):
    start = time.monotonic()
    deadline = start + seconds

    def query(*args):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Boot deadline exceeded")
        return run(["openstack", *args], text=True, capture_output=True,
                   timeout=min(remaining, 30), check=True).stdout.strip()

    while time.monotonic() < deadline:
        status = query("server", "show", "-f", "value", "-c", "status", server)
        if status in {"ERROR", "DELETED"}:
            raise RuntimeError(f"Nova reported {status}")
        if status == "ACTIVE" and booted(query("console", "log", "show", server)):
            return round(time.monotonic() - start, 1)
        time.sleep(max(0, min(5, deadline - time.monotonic())))
    raise TimeoutError("No verified Debian boot before the deadline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("server", type=uuid.UUID)
    args = parser.parse_args()
    try:
        print("PASS: Debian booted. Seconds since the check began:", verify(str(args.server)))
    except FileNotFoundError:
        raise SystemExit("FAIL: the openstack command is missing. Run: source .venv/bin/activate")
    except subprocess.CalledProcessError as exc:
        raise SystemExit(f"FAIL: {exc.stderr.strip()}")
    except (TimeoutError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(f"FAIL: {exc}")
