# Configure SPIFFE X.509 auth to trust SPIRE federation bundle
vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/vault/config/tls/hashibank-root-ca.crt
