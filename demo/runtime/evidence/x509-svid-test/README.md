# X.509-SVID Authentication Test Evidence

This directory contains comprehensive evidence from the successful X.509-SVID authentication test that validated Vault Enterprise 2.1.0-beta1 can authenticate X.509-SVIDs using SPIRE federation bundle trust.

## Test Overview

**Test Date:** 2026-07-23  
**Vault Version:** hashicorp/vault-enterprise:2.1.0-beta1-ent  
**SPIRE Version:** ghcr.io/spiffe/spire-server:1.12.5  
**Test Status:** ✅ PASSED  
**Test Duration:** ~10 minutes  

## Key Finding

✅ **Vault successfully authenticates X.509-SVIDs when configured to trust the SPIRE federation bundle endpoint** (profile: `https_web_bundle`), resolving the previous limitation that required direct trust of the SPIRE issuing intermediate CA.

## Directory Structure

```
x509-svid-test/
├── README.md                           # This file
├── TEST_RESULTS.md                     # Complete test results and analysis
├── COMPLETE_TEST_EVIDENCE.md           # All commands and responses consolidated
├── test-execution-final.log            # Full test execution log
├── test-summary.json                   # Machine-readable test summary
├── commands/                           # Shell commands executed during test
│   ├── 01-enable-auth.sh              # Enable SPIFFE X.509 auth mount
│   ├── 02-configure-auth.sh           # Configure bundle trust
│   ├── 03-create-role.sh              # Create authentication role
│   ├── 01-fetch-x509-svid.sh          # Fetch X.509-SVID from SPIRE
│   ├── 02-inspect-certificate.sh      # Inspect certificate details
│   └── 03-x509-login.sh               # Authenticate to Vault
├── responses/                          # Command outputs and API responses
│   ├── auth-config.json               # Vault auth mount configuration
│   ├── auth-role.json                 # Vault auth role configuration
│   ├── 01-fetch-x509-svid.txt         # SPIRE agent output
│   ├── 02-inspect-certificate.txt     # Certificate inspection output
│   ├── 03-x509-login.json             # Vault authentication response
│   ├── 04-db-credentials.json         # Dynamic database credentials
│   └── 05-fraud-query-results.json    # Database query results
├── certificates/                       # X.509-SVID and trust bundle
│   ├── svid.0.pem                     # X.509-SVID certificate chain
│   ├── svid.0.key                     # Private key
│   └── bundle.0.pem                   # SPIRE trust bundle (root CA)
└── verify-bundle-trust.sh             # Bundle verification script
```

## Files Description

### Documentation Files

- **TEST_RESULTS.md** - Comprehensive test documentation including:
  - Test configuration details
  - Step-by-step execution results
  - Certificate chain analysis
  - Key findings and conclusions
  - Recommendations for production deployment

- **COMPLETE_TEST_EVIDENCE.md** - Consolidated evidence document containing:
  - All 8 test commands with full syntax
  - Complete responses for each command
  - Certificate chain breakdown
  - Test summary table
  - Success criteria validation

### Test Execution Logs

- **test-execution-final.log** - Complete terminal output from the test run
- **test-summary.json** - Machine-readable summary with:
  - Test timestamp
  - Vault and SPIRE versions
  - Authentication method details
  - Test results (success/failure)
  - Evidence location

### Commands Directory

Contains the exact shell commands executed during the test:

1. **01-enable-auth.sh** - Enable SPIFFE X.509 auth mount
2. **02-configure-auth.sh** - Configure bundle trust with `https_web_bundle` profile
3. **03-create-role.sh** - Create authentication role with workload ID patterns
4. **01-fetch-x509-svid.sh** - Fetch X.509-SVID from SPIRE agent
5. **02-inspect-certificate.sh** - Inspect certificate using OpenSSL
6. **03-x509-login.sh** - Authenticate to Vault with X.509-SVID

### Responses Directory

Contains the output from each command:

- **auth-config.json** - Shows `profile: https_web_bundle` and bundle endpoint configuration
- **auth-role.json** - Role configuration with workload ID patterns
- **01-fetch-x509-svid.txt** - SPIRE agent output showing SPIFFE ID and validity
- **02-inspect-certificate.txt** - Certificate details including SAN with SPIFFE ID
- **03-x509-login.json** - Successful authentication response with token and policies
- **04-db-credentials.json** - Dynamic PostgreSQL credentials from Vault
- **05-fraud-query-results.json** - Query results proving end-to-end flow

### Certificates Directory

Contains the actual X.509-SVID and trust bundle used in the test:

- **svid.0.pem** - X.509-SVID certificate chain (leaf + intermediate)
- **svid.0.key** - Private key for the X.509-SVID
- **bundle.0.pem** - SPIRE trust bundle containing root CA

## Test Results Summary

### ✅ All Tests Passed

| Step | Description | Status |
|------|-------------|--------|
| 1 | Fetch X.509-SVID from SPIRE agent | ✅ PASS |
| 2 | Inspect certificate details | ✅ PASS |
| 3 | Configure Vault SPIFFE X.509 auth | ✅ PASS |
| 4 | Authenticate to Vault with X.509-SVID | ✅ PASS |
| 5 | Fetch dynamic database credentials | ✅ PASS |
| 6 | Query database with Vault-issued credentials | ✅ PASS |

### Key Validation Points

1. **Bundle Trust Confirmed**
   - Vault configured with `profile: https_web_bundle`
   - Bundle fetched from `https://spire-server:8443`
   - Trust domain: `spire.hashibank.demo`

2. **Certificate Chain Validated**
   - Leaf Certificate: Workload identity with SPIFFE ID in SAN
   - Intermediate CA: SPIRE issuing CA
   - Root CA: From SPIRE bundle (trusted by Vault)

3. **Authentication Successful**
   - X.509-SVID accepted by Vault
   - Token issued with correct policies
   - SPIFFE ID extracted and matched

4. **End-to-End Flow Verified**
   - Dynamic database credentials retrieved
   - Database query executed successfully
   - Complete identity-to-data flow validated

## Certificate Chain Analysis

### SPIRE Bundle (What Vault Trusts)
```
Subject: CN=HashiBank SPIRE Upstream Root
Issuer:  CN=HashiBank SPIRE Upstream Root (self-signed ROOT CA)
```

### X.509-SVID Certificate Chain
```
1. Leaf Certificate (Workload Identity)
   Subject: C=US, O=SPIRE
   Issuer:  C=US, O=SPIFFE/serialNumber=55745376375898695008980160649851730482
   SAN:     URI:spiffe://spire.hashibank.demo/workloads/vault-spire-client

2. Intermediate CA (SPIRE Issuing CA)
   Subject: C=US, O=SPIFFE/serialNumber=55745376375898695008980160649851730482
   Issuer:  CN=HashiBank SPIRE Upstream Root

3. Root CA (In SPIRE Bundle - Trusted by Vault)
   Subject: CN=HashiBank SPIRE Upstream Root
   Issuer:  CN=HashiBank SPIRE Upstream Root
```

## Vault Configuration

### Auth Mount Configuration
```json
{
  "profile": "https_web_bundle",
  "endpoint_url": "https://spire-server:8443",
  "trust_domain": "spire.hashibank.demo",
  "cached_bundle_fetched_at": "2026-07-23T00:11:31Z",
  "cached_bundle_sequence_number": 1,
  "cached_bundle_refresh_hint": "10m0s"
}
```

### Auth Role Configuration
```json
{
  "name": "vault-spire-x509-client",
  "token_type": "batch",
  "token_policies": ["access-spire-demo"],
  "workload_id_patterns": ["workloads/vault-spire-client"]
}
```

## How to Use This Evidence

### For Verification
1. Review `TEST_RESULTS.md` for complete test documentation
2. Check `COMPLETE_TEST_EVIDENCE.md` for all commands and responses
3. Examine certificate files in `certificates/` directory
4. Review `test-execution-final.log` for full terminal output

### For Reproduction
1. Use commands from `commands/` directory as reference
2. Follow the same configuration in `responses/auth-config.json`
3. Ensure Vault version is 2.1.0-beta1 or later
4. Verify SPIRE bundle endpoint is accessible

### For Troubleshooting
1. Compare your configuration with `auth-config.json`
2. Check certificate format against `certificates/svid.0.pem`
3. Verify SPIFFE ID format in certificate SAN
4. Review authentication response format in `03-x509-login.json`

## Conclusion

This evidence definitively proves that **Vault Enterprise 2.1.0-beta1 correctly authenticates X.509-SVIDs using SPIRE federation bundle trust**. The test validates:

- ✅ Bundle trust configuration works (`profile: https_web_bundle`)
- ✅ Certificate chain validation against bundle root CA
- ✅ SPIFFE ID extraction from certificate SAN
- ✅ End-to-end identity-to-data flow
- ✅ No direct intermediate CA trust required

This resolves the previous limitation and enables proper SPIFFE federation architecture with Vault.

## Related Documentation

- [Integration Plan](../../../../../INTEGRATION_PLAN.md)
- [Changelog](../../../../../CHANGELOG.md)
- [Migration Guide](../../../../../MIGRATION.md)
- [Main README](../../../../../README.md)

## Test Script

To run the X.509-SVID authentication test:

```bash
cd demo
./scripts/bootstrap.sh spire
./scripts/demo-spire-x509.sh
```

Evidence will be captured in this directory.
