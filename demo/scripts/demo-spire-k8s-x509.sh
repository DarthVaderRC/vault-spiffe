#!/usr/bin/env bash
# Scenario A: SPIRE in Kubernetes, from attestation to database access.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

ACTION="${1:-run}"
STEPS=(
  attestation
  fetch-svid
  verify-chain
  vault-login
  database-access
)

run_internal() {
  local command="$1"
  local pause_env="${2:-}"

  compose exec -T demo-tools bash -lc \
    "export PYTHONPATH=/workspace/demo/python KUBECONFIG=/workspace/demo/runtime/kind/kubeconfig-docker ${pause_env}; python /workspace/demo/scripts/internal/spire_k8s_x509_demo.py '$command'"
}

run_flow() {
  local idx

  rm -f "$RUNTIME_DIR/checkpoints/spire-k8s-x509.json"
  for idx in "${!STEPS[@]}"; do
    run_internal "${STEPS[$idx]}" "$(demo_pause_env "$idx")"
  done
}

case "$ACTION" in
  run|status|reset)
    ;;
  attestation|fetch-svid|verify-chain|vault-login|database-access)
    ;;
  *)
    echo "Usage: ./scripts/demo-spire-k8s-x509.sh [status|reset|<step>]" >&2
    exit 1
    ;;
esac

require_spire_k8s_bootstrap
compose up -d demo-tools postgres-hashibank >/dev/null 2>&1

if [[ "$ACTION" == "run" ]]; then
  run_flow
else
  run_internal "$ACTION"
fi
