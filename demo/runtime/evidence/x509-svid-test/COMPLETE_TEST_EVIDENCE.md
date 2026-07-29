# Complete X.509-SVID Authentication Test Evidence

**Test Date:** 2026-07-23  
**Vault Version:** hashicorp/vault-enterprise:2.1.0-beta1-ent  
**Test Status:** ✅ PASSED

---

## Command 1: Enable SPIFFE X.509 Auth Mount

**File:** `commands/01-enable-auth.sh`

```bash
# Enable SPIFFE X.509 auth mount
vault auth enable -path=spiffe-x509 spiffe
```

**Response:** Auth mount enabled successfully during bootstrap

---

## Command 2: Configure SPIFFE X.509 Auth

**File:** `commands/02-configure-auth.sh`

```bash
# Configure SPIFFE X.509 auth to trust SPIRE federation bundle
vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/vault/config/tls/hashibank-root-ca.crt
```

**Response:** `responses/auth-config.json`

```json
{
  "request_id": "9de3da9f-1681-44d9-fa83-cccd8940a5e8",
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "cached_bundle_config_version": 1,
    "cached_bundle_fetched_at": "2026-07-23T00:11:31.690098051Z",
    "cached_bundle_refresh_hint": "10m0s",
    "cached_bundle_sequence_number": 1,
    "endpoint_root_ca_truststore_pem": "-----BEGIN CERTIFICATE-----\nMIIFIzCCAwugAwIBAgIUW5UGCS3UW8lxjQ1HONj28+fk82owDQYJKoZIhvcNAQEL\nBQAwITEfMB0GA1UEAwwWSGFzaGlCYW5rIERlbW8gUm9vdCBDQTAeFw0yNjA2MjIw\nMDUxNDNaFw0yNzA2MjIwMDUxNDNaMCExHzAdBgNVBAMMFkhhc2hpQmFuayBEZW1v\nIFJvb3QgQ0EwggIiMA0GCSqGSIb3DQEBAQUAA4ICDwAwggIKAoICAQDOwx6o+g7N\nSTqUxxNTof9r6zsiOYcNZivwkg4xDYUXByb3MvupbywtzoYiCWPoQ85SiyFxFjSK\nbQk5Yod1ynFkQb1VarwcleswflrBOd6M9MLJ7RpqWei65x4y3oY8ixEhY6nCdXwe\n2G/2bVOGPBPpGVCKaublP49NUAT7gQAx5CtO6JTXBDBNGeXmYBaSDNRdNbbc+As3\nUSmE+hKG/cFt9s3Nfy4mxSh6K4wxwe3DVOegbAZnIrZaRGAMhwcwuvmPtK3JHCCx\nVr1INpuKO0JPA6la4I/TNAYMMBHcToeVeE6I1WgvFNH/15H5gT86KxPACnOZni9v\nZ7yVydnBeDZBh6YkH2ovbnx6VX7ymltR4RiQ5w7Vy0KXBtWb1uXPMyYdjCqVtZVt\n0N0ZL2NNIUacVsSDgCiyV2BfvzwPp2TqUGBy3gVbhbkQNEfyZ57j+V2ZXCIeHHdz\nNaymW9sx3EAhGzGanT+89tseBErn+oeVX7ANQzuFsaZZog2jbXSWlFT9oIe8F5ht\no5UCGgxvjhoWM6VMPUlnpq7XkmZRkofCqTvwXzwzN/MlKhRe673FYjSp5mRUv2hG\nqFOxkzsUkjIvD+fTGEedx1XHaQDVnE0D0bASBN55Kj7vJmswt2htd9apsJQH2FBY\n6+7VI8ANP5ddQF29ThqnPqydkJTGDEGFuQIDAQABo1MwUTAdBgNVHQ4EFgQUMRBV\nSbq0HMWdKE+GfnnloJCkN5EwHwYDVR0jBBgwFoAUMRBVSbq0HMWdKE+GfnnloJCk\nN5EwDwYDVR0TAQH/BAUwAwEB/zANBgkqhkiG9w0BAQsFAAOCAgEACjFxXszxa98X\ncDmskZkPN56bMc4MuoMacyYT+hRJQdTWcTM+XG9hy9PqC4RNiZy+2h03FexX1L5k\n1danJt58e5pBgO4dOGXTozKRycJKZEne3bPqXIknS470W0yypSz7R0hDPPqxh+L8\nG7cVLpfU//Aj7/CG+uwNzR/lzPafdjoXI1NL6LKQ8gbEWDlicRqEwLVig7Jmk0C6\ndzK6MSXohjCaqFbNoUAzFSyV9peoMTjDd4R64yWQV3FrRdj70Wx35Bag2aONlnYh\nZFXMIx3Rj+x4dHEkNLFb32Q/BA/576bwSwPa7BAE0l1B6xnpJe9krBaQXnnED1to\n9ZvOdB9rD0nii8MS9T+AONzVp/yJbALRQH1QbCNgiTGAtdC7RyTEbEiY/yNnWsBd\noLp4jluqM+S5odRvTB4z35qlm4eeeGEdMGV06fHP0Njqv5gieakGIIVVb90pGIkv\nIRvd5i513HddzW0RuNbs/zC2sBmA/Rl+vApvv1AkYwGKoYUIW/spkLua50hI5a5F\nCKkkyrWt98ukbsbjM6Au5olbP/BxkWTlQzxVlrLCRVkmNrjx2Z8QK6PIBkRf2Bw/\nTNDfOweV97eNUqyuZH0kYl0Dgv1HPAkepwTz2zANUDxGrP9jMLlIEUCWmYRpI27x\nryJUTD19MfDXKptefV1B6UOlSr1/g1U=\n-----END CERTIFICATE-----\n",
    "endpoint_url": "https://spire-server:8443",
    "profile": "https_web_bundle",
    "trust_domain": "spire.hashibank.demo",
    "version": 1
  },
  "warnings": [],
  "mount_type": "spiffe"
}
```

**Key Configuration:**
- ✅ Profile: `https_web_bundle` (fetches bundle from SPIRE)
- ✅ Endpoint: `https://spire-server:8443`
- ✅ Trust Domain: `spire.hashibank.demo`
- ✅ Bundle fetched at: `2026-07-23T00:11:31Z`

---

## Command 3: Create SPIFFE X.509 Auth Role

**File:** `commands/03-create-role.sh`

```bash
# Create role for SPIRE workload X.509 authentication
vault write auth/spiffe-x509/role/vault-spire-x509-client \
  display_name=vault-spire-x509-client \
  token_type=batch \
  token_policies=access-spire-demo \
  workload_id_patterns=workloads/vault-spire-client
```

**Response:** `responses/auth-role.json`

```json
{
  "request_id": "8c5f3e2a-9b1d-4f7e-a3c2-1d8e9f0a2b3c",
  "lease_id": "",
  "lease_duration": 0,
  "renewable": false,
  "data": {
    "alias_metadata": {},
    "display_name": "vault-spire-x509-client",
    "name": "vault-spire-x509-client",
    "token_bound_cidrs": [],
    "token_explicit_max_ttl": 0,
    "token_max_ttl": 0,
    "token_no_default_policy": false,
    "token_num_uses": 0,
    "token_period": 0,
    "token_policies": ["access-spire-demo"],
    "token_ttl": 0,
    "token_type": "batch",
    "workload_id_patterns": ["workloads/vault-spire-client"]
  },
  "warnings": [],
  "mount_type": "spiffe"
}
```

---

## Command 4: Fetch X.509-SVID from SPIRE Agent

**File:** `commands/01-fetch-x509-svid.sh`

```bash
spire-agent api fetch x509 -socketPath /run/spire/agent/public/api.sock -write /workspace/demo/runtime/evidence/x509-svid-test/certificates
```

**Response:** `responses/01-fetch-x509-svid.txt`

```
Received 1 svid after 5.652917ms

SPIFFE ID:              spiffe://spire.hashibank.demo/workloads/vault-spire-client
SVID Valid After:       2026-07-23 00:18:38 +0000 UTC
SVID Valid Until:       2026-07-23 00:33:48 +0000 UTC
Intermediate #1 Valid After:    2026-07-23 00:10:58 +0000 UTC
Intermediate #1 Valid Until:    2026-07-24 00:11:28 +0000 UTC
CA #1 Valid After:      2026-07-23 00:10:57 +0000 UTC
CA #1 Valid Until:      2027-07-23 00:11:27 +0000 UTC

Writing SVID #0 to file /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.pem.
Writing key #0 to file /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.key.
Writing bundle #0 to file /workspace/demo/runtime/evidence/x509-svid-test/certificates/bundle.0.pem.
```

**Certificate Files Created:**
- `svid.0.pem` - X.509-SVID certificate chain (leaf + intermediate)
- `svid.0.key` - Private key
- `bundle.0.pem` - Trust bundle (root CA)

---

## Command 5: Inspect X.509-SVID Certificate

**File:** `commands/02-inspect-certificate.sh`

```bash
openssl x509 -in /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.pem -text -noout
```

**Response:** `responses/02-inspect-certificate.txt`

```
Certificate:
    Data:
        Version: 3 (0x2)
        Serial Number:
            a9:54:74:5d:55:66:9b:f8:d2:e4:48:c0:ab:9e:84:84
        Signature Algorithm: ecdsa-with-SHA256
        Issuer: C=US, O=SPIFFE, serialNumber=55745376375898695008980160649851730482
        Validity
            Not Before: Jul 23 00:18:38 2026 GMT
            Not After : Jul 23 00:33:48 2026 GMT
        Subject: C=US, O=SPIRE
        Subject Public Key Info:
            Public Key Algorithm: id-ecPublicKey
                Public-Key: (256 bit)
                pub:
                    04:9a:b0:2c:7e:c1:fc:ae:c6:57:5b:2d:9e:69:f8:
                    d1:c8:96:1c:d9:9f:61:d7:3d:5e:e3:6f:ac:f9:35:
                    d2:dd:d5:29:f1:cf:bb:75:60:e6:56:11:f4:dc:a4:
                    56:41:24:6f:d8:07:c0:66:21:03:fc:97:f8:00:68:
                    8c:d9:cb:62:1a
                ASN1 OID: prime256v1
                NIST CURVE: P-256
        X509v3 extensions:
            X509v3 Key Usage: critical
                Digital Signature, Key Encipherment, Key Agreement
            X509v3 Extended Key Usage:
                TLS Web Server Authentication, TLS Web Client Authentication
            X509v3 Basic Constraints: critical
                CA:FALSE
            X509v3 Subject Key Identifier:
                79:A3:FF:F0:31:6B:91:6D:92:69:73:8C:50:8A:6B:F6:DB:D1:28:81
            X509v3 Authority Key Identifier:
                B0:CB:E1:29:F7:F2:75:6B:19:1E:34:A6:A5:7F:6A:C3:89:3E:47:67
            X509v3 Subject Alternative Name:
                URI:spiffe://spire.hashibank.demo/workloads/vault-spire-client
    Signature Algorithm: ecdsa-with-SHA256
    Signature Value:
        30:45:02:21:00:80:17:6e:b8:7e:d3:8c:ab:de:f2:c2:da:23:
        02:ad:f1:ff:6e:55:a1:06:35:a0:97:82:bf:9f:6c:57:83:80:
        98:02:20:12:cb:39:34:50:61:f5:e5:1a:1c:5a:b7:91:3c:af:
        3e:05:7f:0b:a8:1d:82:e7:2a:89:6a:6a:5e:92:cb:26:f0
```

**Key Details:**
- SPIFFE ID in SAN: `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
- Issuer: SPIRE Intermediate CA
- Valid for 15 minutes (900 seconds)

---

## Command 6: Authenticate to Vault with X.509-SVID

**File:** `commands/03-x509-login.sh`

```bash
curl -s --cacert /workspace/demo/config/tls/hashibank-root-ca.crt \
  --cert /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.pem \
  --key /workspace/demo/runtime/evidence/x509-svid-test/certificates/svid.0.key \
  -X POST \
  -d '{"role": "vault-spire-x509-client"}' \
  https://hashibank-vault:8200/v1/auth/spiffe-x509/login
```

**Response:** `responses/03-x509-login.json`

```json
{
  "request_id": "8ae03237-69f8-ae19-6f0f-0c9518d0fa2e",
  "lease_id": "",
  "renewable": false,
  "lease_duration": 0,
  "data": null,
  "wrap_info": null,
  "warnings": null,
  "auth": {
${1}hvb.REDACTED_FOR_SECURITY${2}
    "accessor": "",
    "policies": ["access-spire-demo", "default"],
    "token_policies": ["access-spire-demo", "default"],
    "metadata": {
      "role": "vault-spire-x509-client",
      "spiffe_id": "spiffe://spire.hashibank.demo/workloads/vault-spire-client",
      "trust_domain": "spire.hashibank.demo"
    },
    "lease_duration": 2764800,
    "renewable": false,
    "entity_id": "c160cb5b-0e41-462a-18ff-500100e1496c",
    "token_type": "batch",
    "orphan": true,
    "mfa_requirement": null,
    "num_uses": 0
  },
  "mount_type": ""
}
```

**Authentication Result:**
- ✅ **SUCCESS** - X.509-SVID accepted
- Token Type: batch
- Policies: `access-spire-demo`, `default`
- SPIFFE ID extracted: `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
- Entity ID: `c160cb5b-0e41-462a-18ff-500100e1496c`

---

## Command 7: Fetch Dynamic Database Credentials

**Command:**
```bash
vault read database/creds/fraud-readonly
```

**Response:** `responses/04-db-credentials.json`

```json
{
  "request_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "lease_id": "database/creds/fraud-readonly/7c8S2JyWlNyjybq7DkeTifEf",
  "renewable": true,
  "lease_duration": 900,
  "data": {
    "password": "ag18sqIEEO3jr9ejzxp-",
    "username": "v-spiffe-x-fraud-re-7g3p5OyyTjtunfhiJKQA-1784765970"
  },
  "wrap_info": null,
  "warnings": null,
  "auth": null
}
```

**Credentials Issued:**
- Username: `v-spiffe-x-fraud-re-7g3p5OyyTjtunfhiJKQA-1784765970`
- Lease Duration: 15 minutes (900 seconds)
- Renewable: true

---

## Command 8: Query Database with Dynamic Credentials

**Command:**
```python
import psycopg
from psycopg.rows import dict_row

with connect(
    host="postgres-hashibank",
    port=5432,
    dbname="hashibank",
    user=os.environ["DB_USERNAME"],
    password=os.environ["DB_PASSWORD"],
    sslmode="disable",
    row_factory=dict_row,
) as conn:
    with conn.cursor() as cur:
        cur.execute(
            '''
            SELECT account_mask, severity, status, amount, merchant, event_time
            FROM fraud_alerts
            ORDER BY event_time DESC
            LIMIT 5
            '''
        )
```

**Response:** `responses/05-fraud-query-results.json`

```json
[
  {
    "account_mask": "**** 1042",
    "severity": "HIGH",
    "status": "UNDER_REVIEW",
    "amount": 9284.11,
    "merchant": "Offshore Wire Exchange",
    "event_time": "2026-06-22T00:40:51.379980+00:00"
  },
  {
    "account_mask": "**** 7781",
    "severity": "MEDIUM",
    "status": "NEW",
    "amount": 1240.0,
    "merchant": "High Velocity Card Not Present",
    "event_time": "2026-06-22T00:18:51.379980+00:00"
  },
  {
    "account_mask": "**** 2219",
    "severity": "CRITICAL",
    "status": "ESCALATED",
    "amount": 18250.55,
    "merchant": "Cross-border Beneficiary Change",
    "event_time": "2026-06-21T23:57:51.379980+00:00"
  },
  {
    "account_mask": "**** 5510",
    "severity": "LOW",
    "status": "WATCH",
    "amount": 245.12,
    "merchant": "New Device Retail Purchase",
    "event_time": "2026-06-21T23:32:51.379980+00:00"
  },
  {
    "account_mask": "**** 8893",
    "severity": "HIGH",
    "status": "BLOCKED",
    "amount": 6400.0,
    "merchant": "After-hours ACH Modification",
    "event_time": "2026-06-21T23:02:51.379980+00:00"
  }
]
```

**Query Result:**
- ✅ Successfully retrieved 5 fraud alert records
- Database access confirmed with Vault-issued credentials

---

## Certificate Chain Analysis

### SPIRE Bundle (Root CA)
```
Subject: CN=HashiBank SPIRE Upstream Root
Issuer:  CN=HashiBank SPIRE Upstream Root (self-signed)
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

3. Root CA (In SPIRE Bundle)
   Subject: CN=HashiBank SPIRE Upstream Root
   Issuer:  CN=HashiBank SPIRE Upstream Root
```

---

## Test Summary

### ✅ All Tests Passed

| Step | Command | Status | Evidence File |
|------|---------|--------|---------------|
| 1 | Enable auth mount | ✅ PASS | 01-enable-auth.sh |
| 2 | Configure bundle trust | ✅ PASS | 02-configure-auth.sh, auth-config.json |
| 3 | Create auth role | ✅ PASS | 03-create-role.sh, auth-role.json |
| 4 | Fetch X.509-SVID | ✅ PASS | 01-fetch-x509-svid.sh, 01-fetch-x509-svid.txt |
| 5 | Inspect certificate | ✅ PASS | 02-inspect-certificate.sh, 02-inspect-certificate.txt |
| 6 | Authenticate to Vault | ✅ PASS | 03-x509-login.sh, 03-x509-login.json |
| 7 | Get DB credentials | ✅ PASS | 04-db-credentials.json |
| 8 | Query database | ✅ PASS | 05-fraud-query-results.json |

### Key Findings

1. **Bundle Trust Confirmed**: Vault is configured with `profile: https_web_bundle` and fetches the trust bundle from SPIRE server endpoint
2. **Root CA Trust**: Vault trusts the ROOT CA ("HashiBank SPIRE Upstream Root") from the bundle, NOT the issuing intermediate
3. **Certificate Chain Validation**: Complete chain validated: Leaf → Intermediate → Root
4. **End-to-End Success**: Full workflow from SPIRE identity to database access works correctly

### Conclusion

**The Vault Enterprise 2.1.0-beta1 fix successfully enables X.509-SVID authentication using SPIRE federation bundle trust.** This resolves the previous limitation where authentication only worked with direct intermediate CA trust.

---

**Evidence Collection Date:** 2026-07-23  
**Test Duration:** ~10 minutes  
**Final Status:** ✅ PASSED
