#!/usr/bin/env bash
# Copy Kolla's own Glance config from cloud01 into private/glance-config, adapted for k8s01.
# The files contain passwords. They go into a Kubernetes Secret, never into Git.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/private/glance-config

fetch() {
  # shellcheck disable=SC2029  # the file name is meant to expand here
  ssh lab@10.77.0.11 "sudo cat /etc/kolla/glance-api/$1"
}

umask 077
mkdir -p "$OUT"
fetch config.json > "$OUT/config.json"
fetch glance-api.conf | sed 's#//10\.77\.0\.11:9292#//10.77.0.12:9292#' > "$OUT/glance-api.conf"
fetch glance-api-uwsgi.ini | sed 's#10\.77\.0\.11:9292#0.0.0.0:9292#' > "$OUT/glance-api-uwsgi.ini"
if ! grep -q '0\.0\.0\.0:9292' "$OUT/glance-api-uwsgi.ini"; then
  echo "error: uWSGI does not bind 10.77.0.11:9292 as expected" >&2
  exit 1
fi
echo "Wrote $OUT"
