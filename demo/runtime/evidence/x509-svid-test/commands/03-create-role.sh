# Create role for SPIRE workload X.509 authentication
vault write auth/spiffe-x509/role/vault-spire-x509-client \
  display_name=vault-spire-x509-client \
  token_type=batch \
  token_policies=access-spire-demo \
  workload_id_patterns=workloads/vault-spire-client
