#!/usr/bin/env bash
# Record the SPIRE integration fallback videos with VHS (brew install vhs).
# Needs a bootstrapped environment: ./scripts/bootstrap.sh && ./scripts/bootstrap.sh spire-k8s
#
#   demo/recordings/record.sh                       # every tape
#   demo/recordings/record.sh spire-k8s-agent k8s-jwt
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$ROOT"

command -v vhs >/dev/null || { echo "vhs is not installed: brew install vhs" >&2; exit 1; }

if [[ $# -eq 0 ]]; then
  set -- spire-k8s-x509 spire-k8s-agent k8s-jwt k8s-mtls identity-at-scale
fi

for tape in "$@"; do
  echo "==> recording media/${tape}.mp4"
  vhs "demo/recordings/${tape}.tape"
done

# Leave scenario D at its baseline for the live run.
"$ROOT/demo/scripts/demo-identity-at-scale.sh" reset >/dev/null
