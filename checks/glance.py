"""Upload a small image to one Glance endpoint, download it, compare it, then delete it.

With --all, download every existing image instead and compare it with the hash Glance recorded.
Listing images can succeed while image storage is broken. These checks cannot.
"""
import argparse
import hashlib
import http.client
import json
import os
import subprocess
import urllib.parse


def connect(url):
    parts = urllib.parse.urlsplit(url)
    if parts.scheme != "http" or not parts.hostname:
        raise ValueError("Use an address such as http://10.77.0.12:9292")
    return http.client.HTTPConnection(parts.hostname, parts.port or 9292, timeout=60)


def verify(url, token, size=1024 * 1024):
    def call(method, path, expected, body=None, kind="application/json"):
        conn = connect(url)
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


def verify_all(url, token):
    """Return the names of all active images, after checking the content of each one."""
    def get(path, read):
        conn = connect(url)
        try:
            conn.request("GET", path, headers={"X-Auth-Token": token})
            response = conn.getresponse()
            if response.status != 200:
                raise RuntimeError(f"GET {path} returned HTTP {response.status}")
            return read(response)
        finally:
            conn.close()

    def digest(algorithm):
        def read(response):
            result = hashlib.new(algorithm)
            while chunk := response.read(1024 * 1024):
                result.update(chunk)
            return result.hexdigest()
        return read

    images, page = [], "/v2/images?limit=100"
    while page:
        body = get(page, json.load)
        images += [image for image in body["images"] if image["status"] == "active"]
        page = body.get("next")
    broken = []
    for image in images:
        try:
            if get(f"/v2/images/{image['id']}/file", digest(image["os_hash_algo"])) == image["os_hash_value"]:
                continue
            reason = "content does not match"
        except (OSError, RuntimeError, http.client.HTTPException) as exc:
            reason = exc
        broken.append(f"{image['name']} ({image['id']}): {reason}")
    if broken:
        raise RuntimeError("broken images:\n  " + "\n  ".join(broken))
    if not images:
        raise RuntimeError("no active images to check")
    return [image["name"] for image in images]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("url", help="for example http://10.77.0.12:9292")
    parser.add_argument("--all", action="store_true", help="check every existing image instead")
    args = parser.parse_args()
    try:
        issued = subprocess.check_output(
            ["openstack", "token", "issue", "-f", "value", "-c", "id"], timeout=30, text=True)
        if args.all:
            print("PASS: every image is readable:", ", ".join(verify_all(args.url, issued.strip())))
        else:
            verify(args.url, issued.strip())
            print("PASS: image upload, download and delete")
    except (OSError, ValueError, KeyError, RuntimeError, subprocess.SubprocessError,
            http.client.HTTPException) as exc:
        raise SystemExit(f"FAIL: {exc}")
