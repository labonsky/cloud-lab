#!/usr/bin/env bash
# Ask Flux to run one release, by committing its digest to the deploy repo on k8s01.
# Usage: k8s/promote.sh rN
# To go back: git -C private/deploy revert --no-edit HEAD && git -C private/deploy push origin HEAD:main
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
DEPLOY=$ROOT/private/deploy
release=${1:-}
die() { echo "error: $*" >&2; exit 1; }

[[ $release =~ ^r[0-9]+$ ]] || die "usage: $0 rN"
[ -d "$DEPLOY/.git" ] || die "clone the deploy repo to private/deploy first"
[ -z "$(git -C "$DEPLOY" status --porcelain)" ] || die "private/deploy has uncommitted changes"
image=$(awk -v r="$release" '$1 == r {print $2}' "$ROOT/private/releases.txt")
[[ $image =~ ^([^@[:space:]]+)@(sha256:[0-9a-f]{64})$ ]] || die "$release is not in private/releases.txt"

cp "$ROOT/k8s/glance.yaml" "$DEPLOY/glance.yaml"
cp "$ROOT/k8s/kustomization.yaml" "$DEPLOY/kustomization.yaml"
cat >> "$DEPLOY/kustomization.yaml" <<K
images:
  - name: glance-api
    newName: ${BASH_REMATCH[1]}
    digest: ${BASH_REMATCH[2]}
K
git -C "$DEPLOY" add glance.yaml kustomization.yaml
if git -C "$DEPLOY" diff --cached --quiet; then die "$release is already the deployed release"; fi
git -C "$DEPLOY" commit -q -m "Deploy glance $release"
git -C "$DEPLOY" push -q origin HEAD:main
echo "Pushed $release. Flux applies it within a minute."
