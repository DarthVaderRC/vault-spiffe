#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
# shellcheck source=lib/common.sh
source "$SCRIPT_DIR/lib/common.sh"

SCENARIO="spire-x509"
CHECKPOINT_FILE="$RUNTIME_DIR/checkpoints/${SCENARIO}.json"

require_spire_overlay_bootstrap

case "${1:-all}" in
  status)
    spire_client_exec "export PYTHONPATH=/workspace/demo/python; cd /workspace/demo && python scripts/internal/spire_x509_demo.py status"
    ;;
  reset)
    spire_client_exec "export PYTHONPATH=/workspace/demo/python; cd /workspace/demo && python scripts/internal/spire_x509_demo.py reset"
    ;;
  fetch-x509|spiffe-x509-auth|db-creds|final-reveal)
    spire_client_exec "export PYTHONPATH=/workspace/demo/python; cd /workspace/demo && python scripts/internal/spire_x509_demo.py $1"
    ;;
  all|"")
    spire_client_exec "export PYTHONPATH=/workspace/demo/python; cd /workspace/demo && python scripts/internal/spire_x509_demo.py all"
    ;;
  *)
    echo "Usage: $0 [all|status|reset|fetch-x509|spiffe-x509-auth|db-creds|final-reveal]" >&2
    exit 1
    ;;
esac
