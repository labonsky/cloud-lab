#!/usr/bin/env bash
# Build one Glance release on cloud01 and push it to the registry on k8s01.
# Usage: k8s/release.sh rN [PACKAGE==VERSION]
# The optional package is a Python package to patch. Prints and records the image digest.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
RECORD=$ROOT/private/releases.txt
REPO=10.77.0.12:5000/glance-api
release=${1:-} patch=${2:-}
die() { echo "error: $*" >&2; exit 1; }
# shellcheck disable=SC2029  # variables are validated and meant to expand here
cloud01() { ssh lab@10.77.0.11 "$@"; }

[[ $release =~ ^r[0-9]+$ ]] || die "usage: $0 rN [PACKAGE==VERSION]"
[[ -z $patch || $patch =~ ^[A-Za-z0-9._-]+==[A-Za-z0-9.]+$ ]] || die "patch must look like PACKAGE==VERSION"
mkdir -p "$ROOT/private"
touch "$RECORD"
if grep -q "^$release " "$RECORD"; then die "$release already exists. Releases are never rebuilt."; fi

running=$(cloud01 "sudo docker inspect -f '{{.Image}}' glance_api")
base=$(cloud01 "sudo docker inspect -f '{{index .RepoDigests 0}}' $running")
revision=$(git -C "$ROOT" rev-parse HEAD)
cloud01 "sudo docker build -t $REPO:$release --build-arg BASE=$base --build-arg RELEASE=$release --build-arg REVISION=$revision --build-arg PATCH=$patch -" < "$ROOT/k8s/Dockerfile" >&2
cloud01 "sudo docker push $REPO:$release" >&2
image=$(cloud01 "sudo docker inspect -f '{{range .RepoDigests}}{{println .}}{{end}}' $REPO:$release" | grep "^$REPO@sha256:" | head -n1)
[ -n "$image" ] || die "the registry returned no digest"
if grep -q " $image " "$RECORD"; then die "$release is identical to an earlier release"; fi
echo "$release $image base=$base patch=${patch:-none} commit=$revision" >> "$RECORD"
echo "$image"
