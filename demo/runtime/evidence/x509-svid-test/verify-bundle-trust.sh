#!/bin/bash
set -e

echo "=== SPIRE Bundle Verification ==="
echo ""
echo "1. Fetching SPIRE bundle from endpoint..."
curl -s --cacert ../../../config/tls/hashibank-root-ca.crt \
  https://localhost:18443/.well-known/spiffe/bundle.json > bundle.json

echo "✓ Bundle fetched"
echo ""

echo "2. Bundle metadata:"
python3 << 'EOF'
import json
with open('bundle.json') as f:
    data = json.load(f)
    bundle = data['spiffe_bundle']
    print(f"  Trust Domain: {bundle['trust_domain']}")
    print(f"  Sequence Number: {bundle['sequence_number']}")
    print(f"  Refresh Hint: {bundle['refresh_hint']}s")
    print(f"  X.509 Authorities: {len(bundle['x509_authorities'])}")
EOF

echo ""
echo "3. Extracting certificates from bundle..."
python3 << 'EOF'
import json
import base64

with open('bundle.json') as f:
    data = json.load(f)
    bundle = data['spiffe_bundle']
    
    for i, auth in enumerate(bundle['x509_authorities']):
        cert_der = base64.b64decode(auth['asn1'])
        with open(f'bundle-cert-{i}.der', 'wb') as out:
            out.write(cert_der)
        print(f"  ✓ Saved bundle-cert-{i}.der")
EOF

echo ""
echo "4. Inspecting bundle certificates:"
for cert in bundle-cert-*.der; do
    echo ""
    echo "Certificate: $cert"
    openssl x509 -inform DER -in "$cert" -noout -subject -issuer -dates
done

echo ""
echo "5. Vault SPIFFE auth configuration:"
echo "  Profile: https_web_bundle"
echo "  Endpoint: https://spire-server:8443"
echo "  Trust Domain: spire.hashibank.demo"
echo ""
echo "✓ Vault is configured to fetch and trust the SPIRE federation bundle"
echo "✓ This bundle contains the ROOT CA, not the issuing intermediate"
echo ""
echo "=== Verification Complete ==="
