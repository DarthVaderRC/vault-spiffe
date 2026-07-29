# Vault SPIFFE X.509-SVID Authentication Test Results

## Test Overview

**Date:** 2026-07-23  
**Vault Version:** hashicorp/vault-enterprise:2.1.0-beta1-ent  
**SPIRE Version:** ghcr.io/spiffe/spire-server:1.12.5  
**Test Objective:** Verify that Vault SPIFFE auth can authenticate X.509-SVIDs using SPIRE federation bundle trust

## Test Configuration

### Vault SPIFFE X.509 Auth Mount
- **Path:** `spiffe-x509`
- **Trust Domain:** `spire.hashibank.demo`
- **Profile:** `https_web_bundle`
- **Bundle Endpoint:** `https://spire-server:8443`
- **Bundle Endpoint CA:** HashiBank Demo Root CA

### SPIRE Workload
- **SPIFFE ID:** `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
- **Selector:** Docker label `org.hashibank.spire-role=vault-spire-client`
- **X.509-SVID TTL:** 900 seconds (15 minutes)

### Vault Role Configuration
- **Role Name:** `vault-spire-x509-client`
- **Token Type:** batch
- **Token Policies:** `access-spire-demo`
- **Workload ID Pattern:** `workloads/vault-spire-client`

## Test Execution

### Step 1: X.509-SVID Acquisition
✅ **SUCCESS** - SPIRE agent issued X.509-SVID

**Certificate Details:**
- Serial Number: `a9:54:74:5d:55:66:9b:f8:d2:e4:48:c0:ab:9e:84:84`
- Issuer: `C=US, O=SPIFFE, serialNumber=55745376375898695008980160649851730482`
- Subject: `C=US, O=SPIRE`
- Valid From: `Jul 23 00:18:38 2026 GMT`
- Valid Until: `Jul 23 00:33:48 2026 GMT`
- Subject Alternative Name: `URI:spiffe://spire.hashibank.demo/workloads/vault-spire-client`

**Certificate Chain:**
1. Leaf Certificate (workload identity)
2. Intermediate CA (SPIRE issuing CA)
3. Root CA (SPIRE upstream root from Vault PKI)

### Step 2: Vault Authentication
✅ **SUCCESS** - X.509-SVID authentication accepted

**Authentication Request:**
```bash
curl --cacert hashibank-root-ca.crt \
  --cert svid.0.pem \
  --key svid.0.key \
  -X POST \
  -d '{"role": "vault-spire-x509-client"}' \
  https://hashibank-vault:8200/v1/auth/spiffe-x509/login
```

**Authentication Response:**
```json
{
  "auth": {
    "client_token": "hvb.AAAAAQL...",
    "policies": ["access-spire-demo", "default"],
    "token_policies": ["access-spire-demo", "default"],
    "metadata": {
      "role": "vault-spire-x509-client",
      "spiffe_id": "spiffe://spire.hashibank.demo/workloads/vault-spire-client",
      "trust_domain": "spire.hashibank.demo"
    },
    "lease_duration": 2764800,
    "token_type": "batch",
    "entity_id": "c160cb5b-0e41-462a-18ff-500100e1496c"
  }
}
```

**Key Observations:**
- ✅ Vault successfully validated the X.509-SVID certificate chain
- ✅ Vault trusted the SPIRE federation bundle fetched from the bundle endpoint
- ✅ Workload identity matched the configured role pattern
- ✅ Batch token issued with correct policies

### Step 3: Dynamic Database Credentials
✅ **SUCCESS** - Retrieved dynamic PostgreSQL credentials

**Credentials Issued:**
- Username: `v-spiffe-x-fraud-re-7g3p5OyyTjtunfhiJKQA-1784765970`
- Lease ID: `database/creds/fraud-readonly/7c8S2JyWlNyjybq7DkeTifEf`
- Lease Duration: 15 minutes
- Renewable: true

### Step 4: Database Query
✅ **SUCCESS** - Queried fraud alerts table

**Query Results:** 5 fraud alert records retrieved
```json
[
  {
    "account_mask": "**** 1042",
    "severity": "HIGH",
    "status": "UNDER_REVIEW",
    "amount": 9284.11,
    "merchant": "Offshore Wire Exchange"
  },
  ...
]
```

## Test Results Summary

### ✅ ALL TESTS PASSED

| Test Step | Status | Details |
|-----------|--------|---------|
| X.509-SVID Fetch | ✅ PASS | SPIRE issued valid workload certificate |
| Certificate Validation | ✅ PASS | OpenSSL verified certificate structure |
| Vault Authentication | ✅ PASS | X.509-SVID accepted with bundle trust |
| Token Issuance | ✅ PASS | Batch token with correct policies |
| Database Access | ✅ PASS | Dynamic credentials retrieved |
| Data Query | ✅ PASS | Successfully queried fraud alerts |

## Key Findings

### 1. Bundle Trust Works Correctly
The Vault 2.1.0-beta1 fix successfully resolves the previous issue where X.509-SVID authentication failed when Vault was configured to trust the SPIRE federation bundle. Previously, authentication only worked when Vault directly trusted the SPIRE issuing intermediate CA, which diverged from the intended "fetch trust bundle from SPIRE" model.

### 2. Certificate Chain Validation
Vault correctly validates the complete certificate chain:
- Leaf certificate (X.509-SVID) → Intermediate CA → Root CA
- All certificates in the chain are validated against the bundle

### 3. SPIFFE ID Extraction
Vault properly extracts the SPIFFE ID from the certificate's Subject Alternative Name (SAN) URI field and matches it against the configured workload ID patterns.

### 4. End-to-End Integration
The complete workflow demonstrates:
- SPIRE workload identity attestation
- X.509-SVID issuance
- Vault authentication with bundle trust
- Dynamic secret generation
- Database access with short-lived credentials

## Evidence Collected

All test evidence is stored in: `/Users/dineshgawande/Documents/code/vault-spiffe/demo/runtime/evidence/x509-svid-test/`

### Directory Structure
```
x509-svid-test/
├── commands/           # Shell commands executed
│   ├── 01-fetch-x509-svid.sh
│   ├── 02-inspect-certificate.sh
│   └── 03-x509-login.sh
├── responses/          # Command outputs and API responses
│   ├── 01-fetch-x509-svid.txt
│   ├── 02-inspect-certificate.txt
│   ├── 03-x509-login.json
│   ├── 04-db-credentials.json
│   ├── 05-fraud-query-results.json
│   ├── auth-config.json
│   └── auth-role.json
├── certificates/       # X.509-SVID and trust bundle
│   ├── svid.0.pem     # Leaf + intermediate chain
│   ├── svid.0.key     # Private key
│   └── bundle.0.pem   # Trust bundle (root CA)
├── test-execution.log
├── test-execution-final.log
├── test-summary.json
└── TEST_RESULTS.md    # This file
```

## Conclusion

**The Vault Enterprise 2.1.0-beta1 X.509-SVID authentication fix is WORKING as intended.**

The test successfully demonstrates that:
1. Vault can authenticate X.509-SVIDs using SPIRE federation bundle trust
2. The `https_web_bundle` profile correctly fetches and validates the trust bundle
3. Certificate chain validation works properly with the bundle
4. The complete SPIFFE identity workflow integrates seamlessly with Vault

This resolves the previous limitation where X.509-SVID authentication required direct trust of the SPIRE issuing intermediate CA, enabling the proper "fetch trust bundle from SPIRE" architecture.

## Recommendations

1. **Production Deployment:** The fix is ready for production use with SPIRE federation
2. **Documentation:** Update Vault SPIFFE auth documentation to highlight bundle trust support
3. **Monitoring:** Implement monitoring for bundle refresh operations (10-minute refresh hint)
4. **Certificate Rotation:** Ensure SPIRE X.509-SVID rotation (15-minute TTL) is properly handled

---

**Test Completed:** 2026-07-23T00:20:00Z  
**Test Duration:** ~10 minutes  
**Test Status:** ✅ PASSED
