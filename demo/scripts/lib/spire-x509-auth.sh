#!/usr/bin/env bash
# SPIRE X.509 SVID authentication configuration and testing functions

SPIRE_X509_AUTH_PATH="${SPIRE_X509_AUTH_PATH:-spiffe-x509}"
SPIRE_X509_VAULT_ROLE="${SPIRE_X509_VAULT_ROLE:-vault-spire-x509-client}"
EVIDENCE_DIR="$RUNTIME_DIR/evidence/x509-svid-test"

configure_vault_spire_x509_auth() {
  local root_token="$1"
  
  echo "Configuring Vault SPIFFE X.509 auth mount..."
  
  # Enable SPIFFE auth mount for X.509 if not already enabled
  if ! vault_exec "VAULT_TOKEN=$root_token vault auth list | grep -q '^${SPIRE_X509_AUTH_PATH}/'"; then
    vault_exec "VAULT_TOKEN=$root_token vault auth enable -path=${SPIRE_X509_AUTH_PATH} spiffe" >/dev/null
    echo "  ✓ Enabled auth mount at ${SPIRE_X509_AUTH_PATH}/"
  else
    echo "  ✓ Auth mount ${SPIRE_X509_AUTH_PATH}/ already exists"
  fi
  
  # Configure the SPIFFE auth mount to trust SPIRE federation bundle
  # This is the key test: using the bundle endpoint instead of direct intermediate trust
  vault_exec "VAULT_TOKEN=$root_token vault write auth/${SPIRE_X509_AUTH_PATH}/config \
    trust_domain=${SPIRE_TRUST_DOMAIN} \
    profile=https_web_bundle \
    endpoint_url=${SPIRE_BUNDLE_ENDPOINT_URL} \
    endpoint_root_ca_truststore_pem=@/vault/config/tls/hashibank-root-ca.crt" >/dev/null
  
  echo "  ✓ Configured trust domain: ${SPIRE_TRUST_DOMAIN}"
  echo "  ✓ Configured bundle endpoint: ${SPIRE_BUNDLE_ENDPOINT_URL}"
  echo "  ✓ Using profile: https_web_bundle"
  
  # Create role for the SPIRE workload
  vault_exec "VAULT_TOKEN=$root_token vault write auth/${SPIRE_X509_AUTH_PATH}/role/${SPIRE_X509_VAULT_ROLE} \
    display_name=${SPIRE_X509_VAULT_ROLE} \
    token_type=batch \
    token_policies=access-spire-demo \
    workload_id_patterns=${SPIRE_WORKLOAD_ID_PATH}" >/dev/null
  
  echo "  ✓ Created role: ${SPIRE_X509_VAULT_ROLE}"
  echo "  ✓ Workload ID pattern: ${SPIRE_WORKLOAD_ID_PATH}"
  
  # Save configuration evidence
  mkdir -p "$EVIDENCE_DIR/commands" "$EVIDENCE_DIR/responses"
  
  cat > "$EVIDENCE_DIR/commands/01-enable-auth.sh" <<EOF
# Enable SPIFFE X.509 auth mount
vault auth enable -path=${SPIRE_X509_AUTH_PATH} spiffe
EOF
  
  cat > "$EVIDENCE_DIR/commands/02-configure-auth.sh" <<EOF
# Configure SPIFFE X.509 auth to trust SPIRE federation bundle
vault write auth/${SPIRE_X509_AUTH_PATH}/config \\
  trust_domain=${SPIRE_TRUST_DOMAIN} \\
  profile=https_web_bundle \\
  endpoint_url=${SPIRE_BUNDLE_ENDPOINT_URL} \\
  endpoint_root_ca_truststore_pem=@/vault/config/tls/hashibank-root-ca.crt
EOF
  
  cat > "$EVIDENCE_DIR/commands/03-create-role.sh" <<EOF
# Create role for SPIRE workload X.509 authentication
vault write auth/${SPIRE_X509_AUTH_PATH}/role/${SPIRE_X509_VAULT_ROLE} \\
  display_name=${SPIRE_X509_VAULT_ROLE} \\
  token_type=batch \\
  token_policies=access-spire-demo \\
  workload_id_patterns=${SPIRE_WORKLOAD_ID_PATH}
EOF
  
  # Capture configuration state
  vault_exec "VAULT_TOKEN=$root_token vault read -format=json auth/${SPIRE_X509_AUTH_PATH}/config" \
    > "$EVIDENCE_DIR/responses/auth-config.json" 2>&1 || true
  
  vault_exec "VAULT_TOKEN=$root_token vault read -format=json auth/${SPIRE_X509_AUTH_PATH}/role/${SPIRE_X509_VAULT_ROLE}" \
    > "$EVIDENCE_DIR/responses/auth-role.json" 2>&1 || true
  
  echo ""
  echo "Evidence captured in: $EVIDENCE_DIR"
}

verify_spire_x509_auth_config() {
  local root_token="$1"
  
  echo ""
  echo "=== Verifying SPIFFE X.509 Auth Configuration ==="
  echo ""
  
  echo "Auth mount configuration:"
  vault_exec "VAULT_TOKEN=$root_token vault read auth/${SPIRE_X509_AUTH_PATH}/config"
  
  echo ""
  echo "Auth role configuration:"
  vault_exec "VAULT_TOKEN=$root_token vault read auth/${SPIRE_X509_AUTH_PATH}/role/${SPIRE_X509_VAULT_ROLE}"
  
  echo ""
  echo "SPIRE bundle endpoint status:"
  curl -s --cacert "$ROOT_CA_FILE" "${SPIRE_BUNDLE_ENDPOINT_HOST_ADDR}/.well-known/spiffe/bundle.json" | python3 -m json.tool || echo "Failed to fetch bundle"
}
