# X.509-SVID Authentication Integration Plan

## Overview

Successfully tested Vault Enterprise 2.1.0-beta1 with X.509-SVID authentication using SPIRE federation bundle trust. This plan outlines all changes needed to integrate this capability into the repository's code and documentation.

---

## 1. README.md Updates

### 1.1 Update "Demo Includes" Section

**Current State:**
```markdown
Current boundary:
- The intended **SPIRE X.509-SVID to Vault SPIFFE auth** path is not enabled.
- Vault still authenticated the SPIRE-issued X.509-SVID only when the SPIFFE auth mount trusted the SPIRE issuing intermediate directly, not the SPIRE federation bundle or root.
- That workaround is intentionally omitted because it diverges from the intended bundle-fetch model and is awkward for rotation.
```

**Planned Change:**
- Remove the "Current boundary" section entirely
- Add new scenario to the numbered list:

```markdown
3. **SPIRE X.509-SVID to Vault auth and DB brokering** *(optional)*
   - SPIRE agent fetch of an X.509-SVID for `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
   - Vault SPIFFE X.509 auth configured from the SPIRE federation bundle
   - Dynamic Postgres credentials and a fraud-alerts query proving the returned Vault token is policy-scoped
4. **SPIRE JWT-SVID to Vault auth and DB brokering** *(optional)*
   - [existing JWT content]
5. **Vault as SPIRE upstream authority** *(optional)*
   - [existing upstream authority content]
```

### 1.2 Update "Running the Demo Flows" Section

**Add new subsection after JWT-SVID demo:**

```markdown
### SPIRE X.509-SVID to Vault auth and dynamic DB access

\`\`\`bash
./scripts/demo-spire-x509.sh
\`\`\`

![SPIRE X.509-SVID to Vault auth and dynamic DB access sequence](./media/sequence-spire-x509.svg)

This flow shows:

- The raw SPIRE agent `fetch x509` response for the `vault-spire-client` workload
- X.509-SVID certificate inspection showing SPIFFE ID in SAN
- Vault `auth/spiffe-x509/config` configured with `profile=https_web_bundle`
- Vault `auth/spiffe-x509/role/vault-spire-x509-client` configuration
- A successful Vault login using X.509-SVID client certificate authentication
- Certificate chain validation: Leaf → Intermediate → Root (from bundle)
- A read of `database/creds/fraud-readonly`
- The resulting Postgres query against `fraud_alerts`
- The prepared `hashibank-fraud-web` page that renders the queried rows

This demonstrates the supported SPIRE-to-Vault X.509 auth path using federation bundle trust, which was enabled in Vault Enterprise 2.1.0-beta1.
```

### 1.3 Update "Demo Notes" Section

**Current problematic text:**
```markdown
- The repo does not ship a SPIRE X.509-SVID-to-Vault auth demo because the clean bundle and root trust model did not authenticate successfully in this lab.
- The only working X.509 workaround we found was to trust the SPIRE issuing intermediate directly, which we intentionally do not ship.
```

**Planned Change:**
```markdown
- The SPIRE X.509-SVID-to-Vault auth demo uses the `https_web_bundle` profile to fetch and trust the SPIRE federation bundle, demonstrating proper certificate chain validation.
- Both SPIRE JWT-SVID and X.509-SVID authentication paths to Vault are supported and demonstrated.
```

### 1.4 Update Default Images Section

**Add note about minimum version:**
```markdown
The Compose file defaults to:

\`\`\`text
hashicorp/vault-enterprise:2.1.0-beta1-ent
\`\`\`

**Note:** X.509-SVID authentication with SPIRE bundle trust requires Vault Enterprise 2.1.0-beta1 or later.
```

---

## 2. DEMO_WALKTHROUGH.md Updates

### 2.1 Add New Demo Scenario Section

**Location:** After "SPIRE JWT-SVID to Vault Auth" section

**Content:**
```markdown
## Demo 4: SPIRE X.509-SVID to Vault Auth and Dynamic DB Access

**Duration:** 5-7 minutes  
**Prerequisites:** SPIRE overlay bootstrapped (`./scripts/bootstrap.sh spire`)

### Setup
\`\`\`bash
./scripts/demo-spire-x509.sh
\`\`\`

### Key Points to Highlight

1. **X.509-SVID Acquisition**
   - SPIRE agent issues X.509-SVID with 15-minute TTL
   - Certificate contains SPIFFE ID in Subject Alternative Name (SAN)
   - Complete chain: Leaf → Intermediate → Root

2. **Vault SPIFFE X.509 Auth Configuration**
   - Profile: `https_web_bundle` (fetches bundle from SPIRE)
   - Endpoint: `https://spire-server:8443`
   - Trust Domain: `spire.hashibank.demo`
   - **Key difference from JWT:** Uses certificate-based mTLS authentication

3. **Bundle Trust Model**
   - Vault fetches SPIRE federation bundle containing ROOT CA
   - Validates complete certificate chain against bundle
   - Does NOT require direct trust of issuing intermediate
   - Automatic bundle refresh (10-minute hint)

4. **Authentication Flow**
   - Client presents X.509-SVID certificate during TLS handshake
   - Vault validates certificate chain against bundle
   - Extracts SPIFFE ID from SAN URI
   - Matches against workload ID patterns in role
   - Issues batch token with configured policies

5. **Dynamic Credentials**
   - Same database secrets workflow as JWT demo
   - Short-lived Postgres credentials (15-minute lease)
   - Query fraud alerts table
   - Demonstrates end-to-end identity-to-data flow

### Talking Points

**Why X.509-SVID?**
- mTLS-based authentication (no bearer token in HTTP headers)
- Certificate rotation handled by SPIRE agent
- Suitable for service-to-service communication
- Complements JWT-SVID for different use cases

**Bundle Trust Benefits**
- Single source of truth (SPIRE federation bundle)
- Automatic trust updates via bundle refresh
- No manual intermediate CA management
- Proper SPIFFE federation model

**Comparison with JWT-SVID**
- X.509: Certificate-based, mTLS, longer-lived (minutes)
- JWT: Token-based, HTTP Bearer, shorter-lived (seconds)
- Both validate against SPIRE trust bundle
- Choose based on protocol requirements

### Demo Flow

1. Show SPIRE agent fetching X.509-SVID
2. Inspect certificate (openssl x509 -text)
3. Show Vault auth configuration (bundle endpoint)
4. Authenticate with X.509-SVID
5. Fetch database credentials
6. Query fraud alerts
7. Show web dashboard

### Expected Output Highlights

- Certificate with SPIFFE ID: `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
- Vault token with policies: `access-spire-demo`, `default`
- Dynamic Postgres username: `v-spiffe-x-fraud-re-*`
- 5 fraud alert records displayed

### Troubleshooting

- If authentication fails, verify Vault version is 2.1.0-beta1 or later
- Check SPIRE bundle endpoint is accessible: `curl -k https://localhost:18443/.well-known/spiffe/bundle.json`
- Verify certificate hasn't expired (15-minute TTL)
```

---

## 3. Bootstrap Script Updates

### 3.1 File: `demo/scripts/bootstrap.sh`

**Location:** End of `bootstrap_spire_overlay()` function

**Current text to remove:**
```bash
Known limitation:
  SPIRE X.509-SVID -> Vault SPIFFE auth is not enabled here because auth still
  failed when Vault trusted the SPIRE federation bundle/root.
  The same workload authenticated only when Vault trusted the SPIRE issuing
  intermediate directly. That workaround is intentionally omitted because it
  diverges from the intended "fetch trust bundle from SPIRE" model.
```

**Replace with:**
```bash
X.509-SVID Authentication:
  SPIRE X.509-SVID -> Vault SPIFFE auth is configured and ready.
  Vault trusts the SPIRE federation bundle using the https_web_bundle profile.
  
  Test with:
    ./scripts/demo-spire-x509.sh
```

### 3.2 Update Comments

**Add comment before `configure_vault_spire_x509_auth` call:**
```bash
  # Configure X.509-SVID authentication (requires Vault Enterprise 2.1.0-beta1+)
  # This uses the https_web_bundle profile to fetch and trust the SPIRE federation bundle
  echo "Configuring Vault SPIRE X.509 auth mount (testing bundle trust)..."
  configure_vault_spire_x509_auth "$root_token"
```

---

## 4. Architecture Documentation Updates

### 4.1 File: `docs/index.html`

**Section to add:** After SPIRE JWT-SVID section

**Content:**
```html
<h3>SPIRE X.509-SVID to Vault Authentication</h3>

<p>
The X.509-SVID authentication flow demonstrates certificate-based workload authentication
using SPIRE-issued X.509 certificates validated against the SPIRE federation bundle.
</p>

<h4>Key Components</h4>
<ul>
  <li><strong>SPIRE Agent:</strong> Issues X.509-SVID certificates to workloads</li>
  <li><strong>Vault SPIFFE Auth:</strong> Validates X.509-SVIDs using bundle trust</li>
  <li><strong>Federation Bundle:</strong> Contains root CA for certificate chain validation</li>
  <li><strong>Certificate Chain:</strong> Leaf → Intermediate → Root (from bundle)</li>
</ul>

<h4>Authentication Flow</h4>
<ol>
  <li>Workload requests X.509-SVID from SPIRE agent</li>
  <li>SPIRE agent issues certificate with SPIFFE ID in SAN</li>
  <li>Workload presents certificate during TLS handshake to Vault</li>
  <li>Vault fetches SPIRE federation bundle (if not cached)</li>
  <li>Vault validates certificate chain against bundle root CA</li>
  <li>Vault extracts SPIFFE ID from certificate SAN</li>
  <li>Vault matches SPIFFE ID against role's workload ID patterns</li>
  <li>Vault issues token with configured policies</li>
</ol>

<h4>Configuration</h4>
<pre><code>vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/path/to/bundle-endpoint-ca.crt

vault write auth/spiffe-x509/role/vault-spire-x509-client \
  token_type=batch \
  token_policies=access-spire-demo \
  workload_id_patterns=workloads/vault-spire-client
</code></pre>

<h4>Benefits</h4>
<ul>
  <li><strong>mTLS-based:</strong> Certificate authentication, no bearer tokens</li>
  <li><strong>Bundle trust:</strong> Single source of truth, automatic updates</li>
  <li><strong>Certificate rotation:</strong> Handled by SPIRE agent</li>
  <li><strong>Chain validation:</strong> Complete trust path verification</li>
</ul>

<h4>Use Cases</h4>
<ul>
  <li>Service-to-service mTLS authentication</li>
  <li>Long-lived workload sessions (minutes vs seconds)</li>
  <li>Environments requiring certificate-based auth</li>
  <li>Complementary to JWT-SVID for different protocols</li>
</ul>
```

---

## 5. Architecture Diagram Creation

### 5.1 New Diagram: `media/sequence-spire-x509.svg`

**Create using:** `media/sequence_diagrams.py`

**Add new function:**
```python
def generate_spire_x509_sequence():
    """Generate SPIRE X.509-SVID to Vault auth sequence diagram."""
    
    diagram = SequenceDiagram()
    
    # Participants
    workload = diagram.add_participant("Workload", "vault-spire-client")
    spire_agent = diagram.add_participant("SPIRE Agent", "spire-agent")
    vault = diagram.add_participant("Vault", "hashibank-vault")
    spire_server = diagram.add_participant("SPIRE Server", "spire-server")
    postgres = diagram.add_participant("PostgreSQL", "postgres-hashibank")
    
    # Step 1: Fetch X.509-SVID
    diagram.add_message(workload, spire_agent, "fetch x509 -socketPath /run/spire/agent/public/api.sock")
    diagram.add_note(spire_agent, "Attest workload\nusing Docker selector")
    diagram.add_message(spire_agent, workload, "X.509-SVID + private key + bundle", style="dashed")
    diagram.add_note(workload, "Certificate contains:\nSPIFFE ID in SAN\n15-minute TTL")
    
    # Step 2: Authenticate to Vault
    diagram.add_message(workload, vault, "POST /v1/auth/spiffe-x509/login\n(mTLS with X.509-SVID)")
    diagram.add_note(vault, "Extract SPIFFE ID from cert SAN")
    
    # Step 3: Fetch bundle if needed
    diagram.add_message(vault, spire_server, "GET /.well-known/spiffe/bundle.json", style="dashed")
    diagram.add_message(spire_server, vault, "Federation bundle (root CA)", style="dashed")
    diagram.add_note(vault, "Validate cert chain:\nLeaf → Intermediate → Root")
    
    # Step 4: Return token
    diagram.add_message(vault, workload, "Vault token + policies", style="dashed")
    diagram.add_note(workload, "Token policies:\naccess-spire-demo")
    
    # Step 5: Get DB credentials
    diagram.add_message(workload, vault, "GET /v1/database/creds/fraud-readonly")
    diagram.add_message(vault, postgres, "CREATE ROLE", style="dashed")
    diagram.add_message(vault, workload, "username + password (15m lease)", style="dashed")
    
    # Step 6: Query database
    diagram.add_message(workload, postgres, "SELECT * FROM fraud_alerts")
    diagram.add_message(postgres, workload, "Fraud alert records", style="dashed")
    
    return diagram.render()
```

**Run to generate:**
```bash
cd media
python3 sequence_diagrams.py
```

### 5.2 Update Main Architecture Diagram

**File:** `media/vault-spiffe-demo-arch.png`

**Add annotation:**
- Add "X.509-SVID Auth" flow from SPIRE overlay to Vault
- Show bundle endpoint connection
- Indicate certificate-based authentication

---

## 6. Evidence and Test Documentation

### 6.1 Keep Test Evidence

**Location:** `demo/runtime/evidence/x509-svid-test/`

**Files to preserve:**
- `TEST_RESULTS.md` - Complete test documentation
- `COMPLETE_TEST_EVIDENCE.md` - Consolidated evidence
- `certificates/` - Sample certificates for reference
- `test-execution-final.log` - Full test log

**Add README:**
```markdown
# X.509-SVID Authentication Test Evidence

This directory contains evidence from the successful X.509-SVID authentication test
that validated Vault Enterprise 2.1.0-beta1 can authenticate X.509-SVIDs using
SPIRE federation bundle trust.

## Files

- `TEST_RESULTS.md` - Complete test results and analysis
- `COMPLETE_TEST_EVIDENCE.md` - All commands and responses consolidated
- `certificates/` - Sample X.509-SVID, key, and bundle
- `test-execution-final.log` - Full test execution log

## Key Finding

Vault successfully authenticates X.509-SVIDs when configured to trust the SPIRE
federation bundle endpoint (profile: https_web_bundle), resolving the previous
limitation that required direct trust of the SPIRE issuing intermediate CA.

## Test Date

2026-07-23
```

---

## 7. Changelog/Migration Guide

### 7.1 Create: `CHANGELOG.md`

```markdown
# Changelog

## [Unreleased]

### Added
- X.509-SVID authentication demo (`demo-spire-x509.sh`)
- SPIFFE X.509 auth configuration in bootstrap script
- Complete test evidence for X.509-SVID authentication
- Architecture documentation for X.509-SVID flow
- Sequence diagram for SPIRE X.509-SVID authentication

### Changed
- Updated README.md to reflect X.509-SVID authentication support
- Updated DEMO_WALKTHROUGH.md with X.509-SVID demo scenario
- Removed "known limitation" warnings about X.509-SVID auth
- Updated default Vault image to 2.1.0-beta1-ent

### Fixed
- X.509-SVID authentication now works with SPIRE federation bundle trust
- Certificate chain validation properly validates against bundle root CA

## [1.0.0] - 2026-07-23

### Initial Release
- Vault-native workload identity patterns with Kubernetes
- SPIRE JWT-SVID to Vault authentication
- Vault as SPIRE upstream authority
- Zero-trust mTLS between Kubernetes microservices
- JWT-SVID minting and validation
- Just-in-time dynamic database credentials
```

### 7.2 Create: `MIGRATION.md`

```markdown
# Migration Guide: X.509-SVID Authentication

## Overview

Vault Enterprise 2.1.0-beta1 introduces support for X.509-SVID authentication
using SPIRE federation bundle trust. This guide helps you migrate from the
previous version where X.509-SVID authentication was not available.

## Prerequisites

- Vault Enterprise 2.1.0-beta1 or later
- SPIRE Server with federation bundle endpoint enabled
- Existing SPIRE workload registrations

## Migration Steps

### 1. Update Vault Version

```bash
export VAULT_ENTERPRISE_IMAGE=hashicorp/vault-enterprise:2.1.0-beta1-ent
```

### 2. Enable SPIFFE X.509 Auth Mount

```bash
vault auth enable -path=spiffe-x509 spiffe
```

### 3. Configure Bundle Trust

```bash
vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/path/to/bundle-endpoint-ca.crt
```

**Key Configuration:**
- `profile=https_web_bundle` - Fetches bundle from SPIRE endpoint
- `endpoint_url` - SPIRE federation bundle endpoint
- `endpoint_root_ca_truststore_pem` - CA for TLS to bundle endpoint (not the SPIRE bundle itself)

### 4. Create Authentication Role

```bash
vault write auth/spiffe-x509/role/my-workload \
  token_type=batch \
  token_policies=my-policy \
  workload_id_patterns=my-workload-path
```

### 5. Test Authentication

```bash
# Fetch X.509-SVID from SPIRE
spire-agent api fetch x509 -socketPath /run/spire/agent/public/api.sock -write /tmp/svid

# Authenticate to Vault
curl --cacert /path/to/vault-ca.crt \
  --cert /tmp/svid/svid.0.pem \
  --key /tmp/svid/svid.0.key \
  -X POST \
  -d '{"role": "my-workload"}' \
  https://vault:8200/v1/auth/spiffe-x509/login
```

## What Changed

### Before (Not Working)
- X.509-SVID authentication failed with bundle trust
- Required direct trust of SPIRE issuing intermediate
- Workaround was not production-ready

### After (Working)
- X.509-SVID authentication works with bundle trust
- Proper SPIFFE federation model
- Automatic bundle refresh
- Production-ready configuration

## Verification

Verify your configuration:

```bash
# Check auth mount config
vault read auth/spiffe-x509/config

# Verify bundle is fetched
# Look for: cached_bundle_fetched_at, cached_bundle_sequence_number

# Check role configuration
vault read auth/spiffe-x509/role/my-workload
```

## Troubleshooting

### Authentication Fails

1. **Check Vault version:**
   ```bash
   vault version
   # Must be 2.1.0-beta1 or later
   ```

2. **Verify bundle endpoint:**
   ```bash
   curl -k https://spire-server:8443/.well-known/spiffe/bundle.json
   ```

3. **Check certificate validity:**
   ```bash
   openssl x509 -in /tmp/svid/svid.0.pem -noout -dates
   ```

4. **Verify SPIFFE ID matches role pattern:**
   ```bash
   openssl x509 -in /tmp/svid/svid.0.pem -noout -text | grep "URI:"
   ```

### Bundle Not Refreshing

- Check `cached_bundle_refresh_hint` in auth config
- Verify network connectivity to bundle endpoint
- Check Vault logs for bundle fetch errors

## Rollback

If you need to rollback:

1. Disable X.509 auth mount:
   ```bash
   vault auth disable spiffe-x509
   ```

2. Revert to previous Vault version
3. Use JWT-SVID authentication instead

## Support

For issues or questions:
- Review test evidence: `demo/runtime/evidence/x509-svid-test/`
- Check Vault logs for authentication errors
- Verify SPIRE server logs for bundle endpoint access
```

---

## 8. Script Documentation Updates

### 8.1 Add Script Header Comment

**File:** `demo/scripts/demo-spire-x509.sh`

**Add at top:**
```bash
#!/usr/bin/env bash
# SPIRE X.509-SVID to Vault Authentication Demo
#
# This script demonstrates X.509-SVID authentication to Vault using
# SPIRE federation bundle trust. It shows:
#
# 1. Fetching X.509-SVID from SPIRE agent
# 2. Inspecting certificate details (SPIFFE ID in SAN)
# 3. Authenticating to Vault with X.509-SVID
# 4. Fetching dynamic database credentials
# 5. Querying fraud alerts with Vault-issued credentials
#
# Prerequisites:
# - SPIRE overlay bootstrapped: ./scripts/bootstrap.sh spire
# - Vault Enterprise 2.1.0-beta1 or later
#
# Usage:
#   ./scripts/demo-spire-x509.sh          # Run full demo
#   ./scripts/demo-spire-x509.sh status   # Show checkpoint status
#   ./scripts/demo-spire-x509.sh reset    # Clear checkpoint state
#
# Evidence is captured in: demo/runtime/evidence/x509-svid-test/
```

---

## 9. Implementation Order

### Phase 1: Core Documentation (Priority: High)
1. Update README.md (remove limitations, add X.509 scenario)
2. Update bootstrap.sh output messages
3. Add script header comments

### Phase 2: Demo Documentation (Priority: High)
4. Update DEMO_WALKTHROUGH.md with X.509 demo
5. Create CHANGELOG.md
6. Create MIGRATION.md

### Phase 3: Architecture Documentation (Priority: Medium)
7. Update docs/index.html
8. Generate sequence diagram (sequence-spire-x509.svg)
9. Update main architecture diagram

### Phase 4: Evidence Preservation (Priority: Low)
10. Add README to evidence directory
11. Organize test artifacts

---

## 10. Testing Checklist

After implementing changes:

- [ ] README.md renders correctly on GitHub
- [ ] DEMO_WALKTHROUGH.md is clear and accurate
- [ ] All links in documentation work
- [ ] Sequence diagram renders correctly
- [ ] Bootstrap script output is accurate
- [ ] demo-spire-x509.sh runs successfully
- [ ] Evidence files are accessible
- [ ] Migration guide is clear and actionable
- [ ] Changelog follows semantic versioning

---

## 11. Success Criteria

Documentation updates are complete when:

1. ✅ No references to "known limitation" remain
2. ✅ X.509-SVID scenario is documented alongside JWT-SVID
3. ✅ Architecture documentation explains bundle trust model
4. ✅ Demo walkthrough provides clear talking points
5. ✅ Migration guide helps users upgrade
6. ✅ All diagrams accurately represent the flow
7. ✅ Test evidence is preserved and documented
8. ✅ Script documentation is comprehensive

---

## Notes

- All changes maintain backward compatibility
- JWT-SVID demo remains unchanged
- SPIRE overlay is still optional
- Evidence directory provides reference implementation
- Focus on clarity: bundle trust vs intermediate trust distinction
