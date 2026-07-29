# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **X.509-SVID Authentication Demo** - New `demo-spire-x509.sh` script demonstrating SPIRE X.509-SVID authentication to Vault using federation bundle trust
- **SPIFFE X.509 Auth Configuration** - Automatic configuration of `auth/spiffe-x509/` mount during SPIRE overlay bootstrap
- **Complete Test Evidence** - Comprehensive test documentation in `demo/runtime/evidence/x509-svid-test/` proving X.509-SVID authentication works with bundle trust
- **Bundle Trust Support** - Vault now correctly validates X.509-SVID certificate chains against SPIRE federation bundle root CA
- **Integration Plan** - Detailed plan for integrating X.509-SVID capability (`INTEGRATION_PLAN.md`)

### Changed
- **Default Vault Image** - Updated from `2.0.0-ent` to `2.1.0-beta1-ent` to support X.509-SVID authentication with bundle trust
- **README.md** - Updated to reflect X.509-SVID authentication support, removed limitation warnings
- **Bootstrap Script** - Replaced "Known limitation" message with success message for X.509 auth configuration
- **Demo Scenarios** - X.509-SVID authentication now listed as first SPIRE demo scenario (before JWT-SVID)
- **Documentation** - Updated all references to reflect both X.509-SVID and JWT-SVID are supported authentication methods

### Fixed
- **X.509-SVID Authentication** - Resolved issue where X.509-SVID authentication failed when Vault was configured to trust SPIRE federation bundle
- **Certificate Chain Validation** - Vault now properly validates complete certificate chain (Leaf → Intermediate → Root) against bundle
- **Bundle Trust Model** - Authentication now works with `profile=https_web_bundle` configuration, eliminating need for direct intermediate CA trust

### Technical Details

#### X.509-SVID Authentication Flow
1. SPIRE agent issues X.509-SVID with SPIFFE ID in Subject Alternative Name (SAN)
2. Workload presents certificate during TLS handshake to Vault
3. Vault fetches SPIRE federation bundle from `https://spire-server:8443` (if not cached)
4. Vault validates certificate chain against bundle root CA
5. Vault extracts SPIFFE ID from certificate SAN and matches against role patterns
6. Vault issues token with configured policies

#### Configuration Example
```bash
vault write auth/spiffe-x509/config \
  trust_domain=spire.hashibank.demo \
  profile=https_web_bundle \
  endpoint_url=https://spire-server:8443 \
  endpoint_root_ca_truststore_pem=@/path/to/bundle-endpoint-ca.crt

vault write auth/spiffe-x509/role/vault-spire-x509-client \
  token_type=batch \
  token_policies=access-spire-demo \
  workload_id_patterns=workloads/vault-spire-client
```

## [1.0.0] - 2026-07-23

### Initial Release

#### Vault-Native Workload Identity
- Zero-trust mTLS between Kubernetes microservices using Vault PKI
- JWT-SVID minting and validation with business metadata
- Just-in-time dynamic database credentials

#### SPIRE Integration
- SPIRE JWT-SVID to Vault authentication
- Vault as SPIRE upstream authority
- SPIRE federation bundle support

#### Infrastructure
- Docker Compose lab environment
- Local `kind` Kubernetes cluster integration
- Automated bootstrap scripts
- Interactive demo scenarios with checkpoints

#### Documentation
- Comprehensive README with setup instructions
- Demo walkthrough with presenter notes
- Architecture documentation (GitHub Pages ready)
- Sequence diagrams for all flows

---

## Version History

- **Unreleased** - X.509-SVID authentication support
- **1.0.0** (2026-07-23) - Initial release with Vault-native identity and SPIRE JWT integration
