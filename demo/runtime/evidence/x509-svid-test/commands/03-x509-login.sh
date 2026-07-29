curl -s --cacert /workspace/demo/config/tls/hashibank-root-ca.crt \
  --cert /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.pem \
  --key /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.key \
  -X POST \
  -d '{"role": "vault-spire-x509-client"}' \
  https://hashibank-vault:8200/v1/auth/spiffe-x509/login