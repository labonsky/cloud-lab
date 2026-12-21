"""Upload a small image to one Glance endpoint, download it, compare it, then delete it.

Listing images can succeed while image storage is broken. This cannot.
"""
import argparse
import http.client
import json
import os
import subprocess
import urllib.parse


def verify(url, token, size=1024 * 1024):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "http" or not parts.hostname:
        raise ValueError("Use an address such as http://10.77.0.12:9292")

    def call(method, path, expected, body=None, kind="application/json"):
        conn = http.client.HTTPConnection(parts.hostname, parts.port or 9292, timeout=60)
        try:
            conn.request(method, path, body, {"X-Auth-Token": token, "Content-Type": kind})
            response = conn.getresponse()
            data = response.read()
        finally:
            conn.close()
        if response.status != expected:
            raise RuntimeError(f"{method} {path} returned HTTP {response.status}")
        return data

    sent = os.urandom(size)
    request = {"name": "glance-check", "disk_format": "raw", "container_format": "bare"}
    image = json.loads(call("POST", "/v2/images", 201, json.dumps(request)))["id"]
    path = f"/v2/images/{image}"
    try:
        call("PUT", f"{path}/file", 204, sent, "application/octet-stream")
        if call("GET", f"{path}/file", 200) != sent:
            raise RuntimeError("Downloaded image differs from the upload")
    finally:
        call("DELETE", path, 204)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="for example http://10.77.0.12:9292")
    args = parser.parse_args()
    try:
        issued = subprocess.check_output(
            ["openstack", "token", "issue", "-f", "value", "-c", "id"], timeout=30, text=True)
        verify(args.url, issued.strip())
        print("PASS: image upload, download and delete")
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError,
            http.client.HTTPException) as exc:
        raise SystemExit(f"FAIL: {exc}")
