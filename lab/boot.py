"""Verify Nova status and a Debian 13 cloud-init console marker."""
import argparse
import subprocess
import time
import uuid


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
        if status == "ACTIVE":
            console = query("console", "log", "show", server)
            if "OPCP_DEBIAN_READY" in console.splitlines():
                return round(time.monotonic() - start, 1)
        time.sleep(max(0, min(5, deadline - time.monotonic())))
    raise TimeoutError("No verified Debian boot before deadline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("server", type=uuid.UUID)
    args = parser.parse_args()
    try:
        print("Verified Debian guest. Seconds since check began", verify(str(args.server)))
    except (TimeoutError, RuntimeError, subprocess.SubprocessError) as exc:
        raise SystemExit(str(exc))
