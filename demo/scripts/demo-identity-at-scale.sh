#!/usr/bin/env bash
# Scenario D: managing identities and entities at scale.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

ACTION="${1:-run}"
STEPS=(
  x509-patterns
  id-design
  front-doors
  policy-at-scale
  lifecycle
)

run_internal() {
  local command="$1"
  local pause_env="${2:-}"

  compose exec -T demo-tools bash -lc \
    "export PYTHONPATH=/workspace/demo/python KUBECONFIG=/workspace/demo/runtime/kind/kubeconfig-docker ${pause_env}; python /workspace/demo/scripts/internal/identity_at_scale_demo.py '$command'"
}

run_flow() {
  local idx

  rm -f "$RUNTIME_DIR/checkpoints/identity-at-scale.json"
  for idx in "${!STEPS[@]}"; do
    run_internal "${STEPS[$idx]}" "$(demo_pause_env "$idx")"
  done
}

case "$ACTION" in
  run|status|reset)
    ;;
  x509-patterns|id-design|front-doors|policy-at-scale|lifecycle)
    ;;
  *)
    echo "Usage: ./scripts/demo-identity-at-scale.sh [status|reset|<step>]" >&2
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
