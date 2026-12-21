#!/usr/bin/env bash
# Write private/glance: Kolla's own Glance config adapted for k8s01, plus an image digest.
# Usage: k8s/render.sh REGISTRY/NAME@sha256:DIGEST
# The output contains passwords. Git ignores private/, and it must stay that way.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
OUT=$ROOT/private/glance
if ! [[ ${1:-} =~ ^([^@[:space:]]+)@(sha256:[0-9a-f]{64})$ ]]; then
  echo "usage: $0 REGISTRY/NAME@sha256:DIGEST" >&2
  exit 2
fi
name=${BASH_REMATCH[1]} digest=${BASH_REMATCH[2]}

fetch() { # Tests set CONFIG_DIR to use local files instead of SSH.
  if [ -n "${CONFIG_DIR:-}" ]; then
    cat "$CONFIG_DIR/$1"
  else
    # shellcheck disable=SC2029  # the file name is meant to expand here
    ssh lab@10.77.0.11 sudo cat "/etc/kolla/glance-api/$1"
  fi
}

umask 077
mkdir -p "$OUT/config"
fetch config.json > "$OUT/config/config.json"
fetch glance-api.conf | sed 's#//10\.77\.0\.11:9292#//10.77.0.12:9292#' > "$OUT/config/glance-api.conf"
fetch glance-api-uwsgi.ini | sed 's#10\.77\.0\.11:9292#0.0.0.0:9292#' > "$OUT/config/glance-api-uwsgi.ini"
if ! grep -q '0\.0\.0\.0:9292' "$OUT/config/glance-api-uwsgi.ini"; then
  echo "error: uWSGI does not bind 10.77.0.11:9292 as expected" >&2
  exit 1
fi

cat > "$OUT/kustomization.yaml" <<K
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: glance
resources:
  - ../../k8s
images:
  - name: glance-api
    newName: $name
    digest: $digest
secretGenerator:
  - name: glance-config
    files:
      - config/config.json
      - config/glance-api.conf
      - config/glance-api-uwsgi.ini
K
echo "Wrote $OUT. Apply with: kubectl apply -k private/glance"
