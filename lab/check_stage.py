"""Authenticated, read-only smoke test through a local kubectl port-forward."""
import http.client
import json
import subprocess
import sys


def check(token, client):
    try:
        client.request("GET", "/v2/images?limit=1", headers={"X-Auth-Token": token})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Image API returned HTTP {response.status}")
        body = json.loads(response.read())
        if not isinstance(body, dict) or not isinstance(body.get("images"), list):
            raise RuntimeError("Missing Glance images list")
    finally:
        client.close()


if __name__ == "__main__":
    try:
        token = subprocess.check_output(
            ["openstack", "token", "issue", "-f", "value", "-c", "id"],
            timeout=30, text=True).strip()
        if not token:
            raise RuntimeError("No Keystone token")
        check(token, http.client.HTTPConnection("127.0.0.1", 19292, timeout=15))
        print("Glance v2 list passed")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError,
            http.client.HTTPException) as exc:
        sys.exit(str(exc))
