# Migration Guide: X.509-SVID Authentication

## Overview

Vault Enterprise 2.1.0-beta1 introduces support for X.509-SVID authentication using SPIRE federation bundle trust. This guide helps you migrate from previous versions where X.509-SVID authentication was not available.

## What's New

### X.509-SVID Authentication Support
- **Bundle Trust Model**: Vault can now authenticate X.509-SVIDs by trusting the SPIRE federation bundle
- **Certificate Chain Validation**: Proper validation of complete certificate chain (Leaf → Intermediate → Root)
- **Automatic Bundle Refresh**: Vault periodically fetches updated bundles from SPIRE server
- **Production Ready**: No workarounds or direct intermediate CA trust required

### Key Benefits
- ✅ Single source of truth (SPIRE federation bundle)
- ✅ Automatic trust updates via bundle refresh
- ✅ No manual intermediate CA management
- ✅ Proper SPIFFE federation model
- ✅ mTLS-based authentication (no bearer tokens)

## Prerequisites

Before migrating, ensure you have:

- **Vault Enterprise 2.1.0 or later (the demo pins 2.2.2)**
- SPIRE Server with federation bundle endpoint enabled
- Existing SPIRE workload registrations
- Network connectivity from Vault to SPIRE bundle endpoint

## Migration Steps

### Step 1: Update Vault Version

Update your Vault Enterprise image to 2.2.2 (2.1.0 is the minimum):

```bash
export VAULT_ENTERPRISE_IMAGE=hashicorp/vault-enterprise:2.2.2-ent
```

For Docker Compose:
```yaml
services:
  vault:
    image: hashicorp/vault-enterprise:2.2.2-ent
```

### Step 2: Verify SPIRE Bundle Endpoint

Ensure your SPIRE server exposes the federation bundle endpoint:

```bash
# Test bundle endpoint accessibility
curl -k https://spire-server:8443/.well-known/spiffe/bundle.json

# Expected response: JSON with trust_domain, sequence_number, and x509_authorities
```

### Step 3: Enable SPIFFE X.509 Auth Mount

Enable the SPIFFE auth method for X.509-SVID authentication:

```bash
vault auth enable -path=spiffe-x509 spiffe
```

### Step 4: Configure Bundle Trust

Configure the auth mount to trust the SPIRE federation bundle:

```bash
vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/path/to/bundle-endpoint-ca.crt
```

**Important Configuration Parameters:**

- `trust_domain`: Your SPIRE trust domain (e.g., `spire.hashibank.demo`)
- `profile`: Must be `https_web_bundle` to fetch bundle from SPIRE
- `endpoint_url`: SPIRE federation bundle endpoint URL
- `endpoint_root_ca_truststore_pem`: CA certificate for TLS to bundle endpoint (NOT the SPIRE bundle itself)

### Step 5: Create Authentication Role

Create a role that maps SPIFFE IDs to Vault policies:

```bash
vault write auth/spiffe-x509/role/my-workload \
  display_name=my-workload \
  token_type=batch \
  token_policies=my-policy \
  workload_id_patterns=my-workload-path
```

**Role Parameters:**

- `display_name`: Human-readable name for the role
- `token_type`: Token type (`batch` recommended for workloads)
- `token_policies`: Vault policies to attach to issued tokens
- `workload_id_patterns`: SPIFFE ID patterns to match (without `spiffe://trust-domain/` prefix)

### Step 6: Test Authentication

Test X.509-SVID authentication:

```bash
# 1. Fetch X.509-SVID from SPIRE agent
spire-agent api fetch x509 \
  -socketPath /run/spire/agent/public/api.sock \
  -write /tmp/svid

# 2. Authenticate to Vault
curl --cacert /path/to/vault-ca.crt \
  --cert /tmp/svid/svid.0.pem \
  --key /tmp/svid/svid.0.key \
  -X POST \
  -H "Content-Type: application/json" \
  -d '{"role": "my-workload"}' \
  https://vault:8200/v1/auth/spiffe-x509/login

# Expected: JSON response with auth.client_token
```

## Configuration Verification

### Verify Auth Mount Configuration

```bash
vault read auth/spiffe-x509/config
```

**Expected Output:**
```
Key                                Value
---                                -----
cached_bundle_fetched_at           2026-07-23T00:11:31Z
cached_bundle_refresh_hint         10m0s
cached_bundle_sequence_number      1
endpoint_url                       https://spire-server:8443
profile                            https_web_bundle
trust_domain                       spire.hashibank.demo
```

### Verify Role Configuration

```bash
vault read auth/spiffe-x509/role/my-workload
```

### Verify Certificate Details

```bash
# Inspect X.509-SVID certificate
openssl x509 -in /tmp/svid/svid.0.pem -noout -text

# Check for:
# - Subject Alternative Name with SPIFFE ID URI
# - Validity period (typically 15 minutes for SPIRE)
# - Issuer (SPIRE intermediate CA)
```

## What Changed

### Before (Not Working)
❌ X.509-SVID authentication failed with bundle trust  
❌ Required direct trust of SPIRE issuing intermediate  
❌ Workaround was not production-ready  
❌ Manual certificate management required  

### After (Working)
✅ X.509-SVID authentication works with bundle trust  
✅ Proper SPIFFE federation model  
✅ Automatic bundle refresh (10-minute hint)  
✅ Production-ready configuration  
✅ No manual intermediate CA trust needed  

## Comparison: X.509-SVID vs JWT-SVID

Both authentication methods are now supported. Choose based on your use case:

| Feature | X.509-SVID | JWT-SVID |
|---------|------------|----------|
| **Authentication Method** | mTLS (certificate-based) | HTTP Bearer token |
| **Token Location** | TLS handshake | HTTP Authorization header |
| **Typical TTL** | Minutes (e.g., 15 min) | Seconds (e.g., 60 sec) |
| **Rotation** | SPIRE agent handles | Application fetches new token |
| **Use Case** | Service-to-service mTLS | API authentication, web services |
| **Bundle Trust** | ✅ Supported | ✅ Supported |

## Troubleshooting

### Authentication Fails

**1. Check Vault Version**
```bash
vault version
# Must be 2.1.0 or later
```

**2. Verify Bundle Endpoint Accessibility**
```bash
curl -k https://spire-server:8443/.well-known/spiffe/bundle.json
# Should return JSON with trust bundle
```

**3. Check Certificate Validity**
```bash
openssl x509 -in /tmp/svid/svid.0.pem -noout -dates
# Ensure certificate is not expired
```

**4. Verify SPIFFE ID Matches Role Pattern**
```bash
openssl x509 -in /tmp/svid/svid.0.pem -noout -text | grep "URI:"
# Should show: URI:spiffe://trust-domain/workload-path
```

**5. Check Vault Logs**
```bash
# Look for authentication errors or bundle fetch failures
docker logs hashibank-vault 2>&1 | grep -i "spiffe\|x509"
```

### Bundle Not Refreshing

**Check Bundle Configuration:**
```bash
vault read auth/spiffe-x509/config
# Look for: cached_bundle_fetched_at, cached_bundle_refresh_hint
```

**Verify Network Connectivity:**
```bash
# From Vault container
curl -k https://spire-server:8443/.well-known/spiffe/bundle.json
```

**Check Vault Logs for Bundle Fetch Errors:**
```bash
docker logs hashibank-vault 2>&1 | grep -i "bundle"
```

### Certificate Chain Validation Fails

**Verify Certificate Chain:**
```bash
# Extract certificates from SPIRE response
openssl crl2pkcs7 -nocrl -certfile /tmp/svid/svid.0.pem | \
  openssl pkcs7 -print_certs -noout -text

# Should show:
# 1. Leaf certificate (workload identity)
# 2. Intermediate CA (SPIRE issuing CA)
```

**Verify Bundle Contains Root CA:**
```bash
curl -k https://spire-server:8443/.well-known/spiffe/bundle.json | \
  python3 -c "import sys, json; print(json.load(sys.stdin)['spiffe_bundle']['x509_authorities'])"
```

## Rollback Procedure

If you need to rollback:

### 1. Disable X.509 Auth Mount
```bash
vault auth disable spiffe-x509
```

### 2. Revert Vault Version
```bash
export VAULT_ENTERPRISE_IMAGE=hashicorp/vault-enterprise:2.0.0-ent
# Restart Vault with previous version
```

### 3. Use JWT-SVID Authentication Instead
```bash
# JWT-SVID authentication remains available
vault auth enable -path=spire-jwt spiffe
vault write auth/spire-jwt/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443
```

## Demo Environment

To test X.509-SVID authentication in the demo environment:

```bash
# 1. Bootstrap SPIRE overlay
cd demo
./scripts/bootstrap.sh spire

# 2. Run X.509-SVID demo
./scripts/demo-spire-x509.sh

# 3. Review test evidence
cat runtime/evidence/x509-svid-test/TEST_RESULTS.md
```

## Additional Resources

- [Vault SPIFFE Auth Documentation](https://developer.hashicorp.com/vault/docs/auth/spiffe)
- [SPIRE Federation Documentation](https://spiffe.io/docs/latest/spire-about/federation/)
- Test evidence: `demo/runtime/evidence/x509-svid-test/`, written locally by `./scripts/demo-spire-x509.sh` (not committed, because it holds short-lived credentials)
- [Integration Plan](INTEGRATION_PLAN.md)
- [Changelog](CHANGELOG.md)

## Support

For issues or questions:

1. **Review Test Evidence**: Run `./scripts/demo-spire-x509.sh`, then check `demo/runtime/evidence/x509-svid-test/` for the captured requests and responses
2. **Check Vault Logs**: Look for authentication or bundle fetch errors
3. **Verify SPIRE Logs**: Check SPIRE server logs for bundle endpoint access
4. **Consult Documentation**: Review Vault SPIFFE auth and SPIRE federation docs

## Summary

X.509-SVID authentication with SPIRE bundle trust is available from Vault Enterprise 2.1.0. The migration is straightforward:

1. ✅ Update to Vault Enterprise 2.1.0 or later (demo pins 2.2.2)
2. ✅ Enable `auth/spiffe-x509` mount
3. ✅ Configure with `profile=https_web_bundle`
4. ✅ Create roles with workload ID patterns
5. ✅ Test authentication with SPIRE-issued X.509-SVIDs

No workarounds or manual intermediate CA trust required!
