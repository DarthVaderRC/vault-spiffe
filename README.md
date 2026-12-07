![HashiCorp Vault + SPIFFE](./media/vault-spiffe-header-image.png)

# SPIFFE with HashiCorp Vault Demo

This repository contains a runnable local HashiBank demo that shows how **HashiCorp Vault** can act as a control plane for SPIFFE-aligned workload identity. It pairs a single Vault Enterprise cluster in Docker Compose with a local `kind` cluster for Kubernetes workloads. SPIRE runs inside that cluster with Vault as its upstream root, and a Docker Compose SPIRE overlay is kept as a fallback. The lab requires **Vault Enterprise** because the SPIFFE auth and SPIFFE secrets engine features used here are Enterprise features.

For a presenter-oriented talk track, use [demo/DEMO_WALKTHROUGH.md](./demo/DEMO_WALKTHROUGH.md). For the SPIRE integration session (scenarios A to E, about 24 minutes), use [demo/runbooks/spire-integration.md](./demo/runbooks/spire-integration.md).

For a GitHub Pages-ready architecture guide, open [docs/index.html](./docs/index.html).

## The demo includes the following scenarios

> **Note:** The first two sub-use cases use different identity artifacts on purpose. The Kubernetes mTLS path uses a PKI-issued X.509 certificate with a SPIFFE URI SAN because the destination protocol is mTLS. The Kubernetes JWT path uses a Vault-minted JWT-SVID because the destination is a downstream verifier using discovery and JWKS. This is protocol fit in the demo, not a blanket recommendation that every workload should prefer one over the other.

1. **SPIRE in Kubernetes with Vault** *(SPIRE integration path)*
   - SPIRE server and agent inside `kind`: `k8s_psat` node attestation and the `k8s` workload attestor
   - Vault PKI (`spire-pki`) as SPIRE's upstream root; SPIRE server logs in to Vault with Kubernetes auth, not a static token
   - One Vault SPIFFE auth mount (`auth/spire`) that accepts X.509-SVIDs and JWT-SVIDs from SPIRE
   - **Scenario A:** attestation, X.509-SVID, trust chain to the Vault root, mTLS login, dynamic Postgres credentials
   - **Scenario B:** spiffe-helper and Vault Agent SPIFFE auto-auth as sidecars, so the app has no Vault or SPIFFE code
   - **Scenario D:** managing identities and entities at scale: X.509 patterns and entity count, SPIFFE ID design, duplicate entities, templated policy and groups, lifecycle and cleanup
1. **Vault-native workload identity patterns** *(no SPIRE)*
   - Local `kind` cluster with real service account tokens
   - Vault `auth/kubernetes` as the initial trust source
   - **Sub-use case A1 (scenario E):** Kubernetes auth -> Vault-issued X.509 identities for `payments-api` and `mtls-backend` -> zero-trust mTLS -> payment settlement status -> certificate rotation with one entity
   - **Sub-use case A2 (scenario C):** Kubernetes auth -> JWT-SVID minting with business metadata -> discovery and JWKS retrieval -> claim-authorized relationship insights API -> next-best action
1. **SPIRE X.509-SVID to Vault auth and DB brokering** *(Docker Compose fallback)*
   - SPIRE agent fetch of an X.509-SVID for `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
   - Vault SPIFFE X.509 auth configured from the SPIRE federation bundle
   - Dynamic Postgres credentials and a fraud-alerts query proving the returned Vault token is policy-scoped
1. **SPIRE JWT-SVID to Vault auth and DB brokering** *(Docker Compose fallback)*
   - SPIRE agent fetch of a JWT-SVID for `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
   - Vault SPIFFE JWT auth configured from the SPIRE federation bundle
   - Dynamic Postgres credentials and a fraud-alerts query proving the returned Vault token is policy-scoped
1. **Vault as SPIRE upstream authority** *(Docker Compose fallback)*
   - Vault PKI root exposed at `spire-pki/`
   - SPIRE server configured with `upstreamauthority_vault`
   - SPIRE workload SVID chain validated back to the Vault-managed root

An obvious follow-on pattern is exchanging a Vault-minted JWT-SVID for cloud credentials through web identity federation, but this repository keeps that as a deferred extension instead of pretending the local lab implements it today.

## Demo architecture

![Vault control plane with kind overlay and optional SPIRE overlay](./media/vault-spiffe-demo-arch.png)
*Anchor visual of the recommended kind-based demo architecture*

## Repository layout

| Path | Purpose |
| --- | --- |
| `README.md` | Repository overview, setup, and operator runbook |
| `docs/` | GitHub Pages-ready architecture site, living spec, and local publishing notes |
| `demo/DEMO_WALKTHROUGH.md` | Live-demo talk track and highlight cues |
| `demo/runbooks/` | Per-session runbooks with pre-flight, live-run tables and backup plans |
| `demo/recordings/` | VHS tapes for the fallback videos in `media/`; regenerate with `generate_tapes.py`, record with `record.sh` (needs `brew install vhs`) |
| `demo/kind/manifests/spire/` | SPIRE server and agent for the kind cluster (kustomize) |
| `demo/` | Docker Compose lab, kind overlay assets, bootstrap scripts, Python scenario runners, and demo apps |

## Prerequisites

- Docker Desktop or Docker Engine with Compose v2
- `kubectl`
- `kind`
- A Vault Enterprise license file at `license.hclic` in the repository root

Run the following commands from `demo/` unless noted otherwise.

## Default images and ports

The Compose file defaults to:

```text
hashicorp/vault-enterprise:2.2.2-ent
```

> **Note:** X.509-SVID authentication with SPIRE bundle trust needs Vault Enterprise 2.1.0 or later. The demo pins 2.2.2, which also adds Vault Agent SPIFFE auto-auth (2.2.1) and the TPM auth method (2.2.0).

Override the image with:

```bash
export VAULT_ENTERPRISE_IMAGE=hashicorp/vault-enterprise:2.2.2-ent
```

Default host ports:

```text
hashibank-vault  -> https://localhost:18200
kind API         -> https://127.0.0.1:16443
perf replica     -> https://localhost:19200 (optional workflow)
spire bundle     -> https://localhost:18444 (SPIRE in kind, via NodePort 30843)
spire bundle     -> https://localhost:18443 (Docker Compose SPIRE fallback)
postgres         -> 127.0.0.1:15432 (loopback only, reached by pods through host.docker.internal)
```

Override the host ports with:

```bash
export HASHIBANK_VAULT_HOST_PORT=18200
export HASHIBANK_VAULT_PERF_HOST_PORT=19200
export SPIRE_BUNDLE_ENDPOINT_HOST_PORT=18443
export HASHIBANK_POSTGRES_HOST_PORT=15432
```

The kind bundle port (18444) is fixed in `demo/kind/kind-config.yaml` because kind publishes ports only when it creates the cluster.

## Bootstrapping

Bootstrap the recommended demo path:

```bash
cd demo
./scripts/bootstrap.sh
```

That script:

1. Starts the HashiBank Vault cluster and demo tools
1. Regenerates Vault TLS assets so the cluster is reachable from pods through `host.docker.internal`
1. Configures the base Vault PKI, SPIFFE, and trust-bundle state for the Kubernetes-native flows
1. Creates a local `kind` cluster on a fixed API port
1. Configures Vault `auth/kubernetes` against that cluster
1. Builds and loads the local workload images into `kind`
1. Creates workload pods, downstream consumers, and the trust assets they need
1. Verifies that pods can reach Vault and that the new consumers are ready

The local lab deliberately separates the **public issuer** from the **pod reachability path**:

- `https://vault.demo.internal:18200` is the canonical Vault and OIDC issuer URL
- `host.docker.internal` is the bridge address pods use to reach the host-side Vault cluster

Review the configured environment before the live scenarios:

```bash
./scripts/bootstrap.sh review
```

The review output is split into logical sections and pauses until you press `n`. It shows:

- SPIFFE engine configuration
- Vault Kubernetes auth configuration and bound roles
- PKI and SPIFFE issuer roles used by the Kubernetes workloads
- demo namespace service accounts, pods, and services

## Bootstrapping SPIRE in Kubernetes

After the base bootstrap, deploy SPIRE into the kind cluster:

```bash
./scripts/bootstrap.sh spire-k8s
```

This command:

1. Configures Vault `spire-pki/` as SPIRE's upstream root and a Kubernetes auth role (`spire-server`) for SPIRE server's service account
1. Pulls the SPIRE 1.16.0, spiffe-helper 0.12.3 and Vault images inside the kind node
1. Deploys SPIRE server (StatefulSet, sqlite on a PVC) and agent (DaemonSet) from `demo/kind/manifests/spire/`, with `k8s_psat` node attestation and the `k8s` workload attestor
1. Publishes the SPIRE bundle endpoint on `https://localhost:18444` and configures `auth/spire/` in Vault to trust it (`https_web_bundle`)
1. Onboards the workloads in Vault the way a pipeline would: a named entity per workload with an alias whose name is the SPIFFE ID, the `fraud-ops-apps` templated policy, and the `fraud-ops-db-readers` group
1. Registers `fraud-scorer`, `fraud-reporter` and `ledger-sync` in SPIRE on `k8s:ns` and `k8s:sa` selectors and starts them in the `fraud-ops` namespace

The command is safe to rerun. If the kind cluster was created before the bundle port mapping existed, it stops and prints the commands to recreate the cluster.

To show the SPIRE control plane, attested agents, registration entries and Vault auth config:

```bash
./scripts/bootstrap.sh spire-k8s-status
```

## Docker Compose SPIRE overlay (fallback)

Bootstrap the Docker Compose SPIRE overlay:

```bash
./scripts/bootstrap.sh spire
```

This opt-in command:

1. Reuses the base Vault and kind environment from `./scripts/bootstrap.sh`
1. Starts `spire-server`, `spire-agent`, and `hashibank-spire-client`
1. Configures Vault PKI and a dedicated Vault token for SPIRE `upstreamauthority_vault`
1. Starts Postgres and configures Vault Database secrets for short-lived fraud-readonly access
1. Publishes a SPIRE federation bundle endpoint on `https://localhost:18443`
1. Configures `auth/spire-jwt/` in Vault to trust the SPIRE federation bundle
1. Registers the `vault-spire-client` workload and verifies that it can fetch SPIRE SVIDs

To reprint the SPIRE overlay status without rerunning setup:

```bash
./scripts/bootstrap.sh spire-status
```

This overlay uses `join_token` node attestation, the `docker` workload attestor and a static Vault token for the upstream authority. Use it when kind is not available; the Kubernetes path above is the one to present.

## Running the demo flows

Each demo script supports:

- No argument to run the full scenario, pausing after every call
- `status` to show the current checkpoint status
- `reset` to clear the saved checkpoint state

Each scenario script runs the checkpoints in order and pauses after every call until you press `Enter`, so each request and response stays on screen. Every call prints:

- The Vault CLI or local inspection command being run
- The raw response or file content
- Decoded JWT claims where relevant

### Scenario A: SPIRE in Kubernetes, from attestation to database access

```bash
./scripts/demo-spire-k8s-x509.sh
```

Run this after `./scripts/bootstrap.sh spire-k8s`.

![SPIRE in Kubernetes: attestation to database access](./media/sequence-spire-k8s-x509.svg)

This flow shows:

- The attested agent (`k8s_psat`), the `fraud-scorer` registration entry and the pod facts its selectors match
- The pod fetching an X.509-SVID from the Workload API, with the SPIFFE ID in the URI SAN
- The chain from the SVID through the SPIRE intermediate to the Vault `spire-pki` root, with matching fingerprints
- An mTLS login to `auth/spire` with the SVID as the only credential, and the entity whose alias is the SPIFFE ID
- A dynamic Postgres login and a `fraud_alerts` query run from the pod

### Scenario B: Vault Agent SPIFFE auto-auth, no app code

```bash
./scripts/demo-spire-k8s-agent.sh
```

![Vault Agent SPIFFE auto-auth with a SPIRE JWT-SVID](./media/sequence-spire-k8s-agent.svg)

The `fraud-reporter` pod runs spiffe-helper, Vault Agent and an app that only reads a file. This flow shows:

- The sidecar configs, including the Agent `auto_auth { method "spiffe" }` stanza (`type = "jwt"`, `svid_token_file`, `role`)
- The JWT-SVID claims kept fresh on a memory-backed volume
- Agent log lines for each login and template render, and one entity for the workload
- The app querying Postgres with the rendered credentials
- A full rotation: new JWT-SVID, Agent re-login, new database user, no restart

The JWT-SVID and the Vault token both live 60 seconds so the rotation shows on screen.

### Scenario D: managing identities and entities at scale

```bash
./scripts/demo-identity-at-scale.sh
```

![Identity and entity management at scale](./media/sequence-entity-scale.svg)

Five checkpoints, each answering an architect's question:

- `x509-patterns`: which X.509 pattern creates Vault entities (PKI issuance, SPIRE upstream root, SPIRE SVID login)
- `id-design`: five replicas give 1 entity with a per-service SPIFFE ID and 5 with per-pod IDs
- `front-doors`: one workload using SPIFFE and Kubernetes auth gets two entities until they are merged
- `policy-at-scale`: one role, one templated policy and one group serve every workload in the namespace
- `lifecycle`: entities outlive their pods; a hygiene job finds stale ones against SPIRE's entries and deletes them

`./scripts/demo-identity-at-scale.sh reset` restores the starting state so the scenario can be rerun.

### Zero-trust mTLS between Kubernetes microservices (scenario E)

```bash
./scripts/demo-k8s-mtls.sh
```

![Zero-trust mTLS between Kubernetes microservices sequence](./media/sequence-k8s-mtls.svg)

This flow runs through Kubernetes auth, dual PKI issuance, backend certificate inspection, and an in-cluster zero-trust mTLS call. It shows:

- The bound Kubernetes auth role for the `payments-api` service account
- The matching Kubernetes auth role and PKI role for `mtls-backend`
- The login response from `auth/kubernetes/login` for the caller workload
- The PKI role definitions and certificate issuance responses for both sides of the mTLS exchange
- The raw `openssl x509 -text` output for the backend certificate, including the SPIFFE URI SAN
- The payment status response proving that `payments-api` verified the backend SPIFFE ID and `mtls-backend` authorized the client SPIFFE ID
- A rotation step: three re-logins and reissued certificates with new serials, one entity, and no change in the entity count

### Cross-network API authentication using JWT-SVID (scenario C)

```bash
./scripts/demo-k8s-jwt.sh
```

![Cross-network JWT-SVID authentication sequence](./media/sequence-k8s-jwt.svg)

This flow runs through Kubernetes auth, JWT minting, discovery and JWKS retrieval, and a protected call to the relationship insights API. It shows:

- The bound Kubernetes auth role for the `relationship-assistant` service account
- The login response from `auth/kubernetes/login`
- The raw minted JWT-SVID, including business claims such as `bank`, `application`, `line_of_business`, and `customer_data_domain`
- The discovery document and JWKS output
- The validated claims and authorization outcome returned by `jwt-consumer`
- The masked relationship insights and next-best action rendered at `http://localhost:18082/`
- The public issuer value (`vault.demo.internal`) and the local host-bridge reachability pattern used by the lab

### Just-in-time dynamic database credentials

```bash
./scripts/demo-k8s-jit.sh
```

![Just-in-time dynamic database credentials sequence](./media/sequence-k8s-jit.svg)

This flow reuses the same Kubernetes-verified `relationship-assistant` identity
and brokers a short-lived Postgres credential from Vault's database secrets
engine. It shows:

- The Kubernetes auth login that returns a token carrying the
  `identity-assistant-k8s-jit` policy
- A brand-new dynamic Postgres user minted on demand from
  `database/creds/assistant-insights-readonly` with a 5-minute lease
- A read-only query against the `customer_relationships` table running as that
  ephemeral user
- Lease revocation that immediately makes the credential stop working, proving
  just-in-time, revocable access

### SPIRE X.509-SVID to Vault auth and dynamic DB access

```bash
./scripts/demo-spire-x509.sh
```

Run this after `./scripts/bootstrap.sh spire` (Docker Compose fallback).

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

This demonstrates the supported SPIRE-to-Vault X.509 auth path using federation bundle trust, which needs Vault Enterprise 2.1.0 or later.

### SPIRE JWT-SVID to Vault auth and dynamic DB access

```bash
./scripts/demo-spire-jwt.sh
```

Run this after `./scripts/bootstrap.sh spire`.

![SPIRE JWT-SVID to Vault auth and dynamic DB access sequence](./media/sequence-spire-jwt.svg)

This flow shows:

- The raw SPIRE agent `fetch jwt` response for the `vault-spire-client` workload
- Decoded JWT claims for `spiffe://spire.hashibank.demo/workloads/vault-spire-client`
- Vault `auth/spire-jwt/config` and `auth/spire-jwt/role/vault-spire-client`
- A successful Vault login using `Authorization: Bearer <jwt-svid>`
- A read of `database/creds/fraud-readonly`
- The resulting Postgres query against `fraud_alerts`
- The prepared `hashibank-fraud-web` page that renders the queried rows

This is another supported SPIRE-to-Vault auth path in the local demo because it matches the documented SPIRE federation-bundle and Vault SPIFFE JWT auth model.

### Vault as SPIRE upstream authority

```bash
./scripts/demo-spire-upstreamauthority.sh
```

Run this after `./scripts/bootstrap.sh spire`.

![Vault as SPIRE upstream authority sequence](./media/sequence-spire-upstreamauthority.svg)

This flow shows:

- The Vault `spire-pki/cert/ca` root certificate used by the SPIRE upstream authority plugin
- A SPIRE-issued X.509-SVID fetched from the Workload API
- The issuing intermediate in the SPIRE workload chain
- `openssl verify` proving that the workload SVID chains back to the Vault-managed root certificate

This proves the supported **Vault to SPIRE upstream authority** integration for X.509 CA delegation. It is intentionally not presented as JWT key publication because `upstreamauthority_vault` does not publish JWT signing keys.

## SPIFFE engine behaviour on performance replica

To test how the SPIFFE secrets engine behaves on a performance replica when `jwt_issuer_url` is omitted from the mount configuration, run:

```bash
./scripts/perf-repl-spiffe-issuer.sh
```

![SPIFFE issuer on a Vault performance replica sequence](./media/sequence-perf-replica-issuer.svg)

This opt-in workflow:

1. Reuses the demo primary cluster `hashibank-vault` and bootstraps it first if needed
1. Starts a performance replica cluster as `hashibank-vault-perf`
1. Enables performance replication from `hashibank-vault` to the replica
1. Enables a new SPIFFE mount on the primary at `spiffe-default-issuer/` without `jwt_issuer_url`
1. Authenticates to the replica through a replicated AppRole
1. Mints a JWT-SVID from the replica and decodes its `iss` claim

The script prints:

- The replicated SPIFFE mount config read from both clusters
- The OIDC discovery documents for the new mount on both clusters
- The observed `iss` value from the JWT minted on the performance replica
- Whether that `iss` matches the primary cluster API address or the replica cluster API address

Artifacts will be saved at:

- `demo/runtime/generated/perf-repl-spiffe-issuer-result.json`
- `demo/runtime/generated/perf-repl-spiffe-issuer.jwt`

To reprint the captured evidence without rerunning the workflow:

```bash
./scripts/perf-repl-spiffe-issuer.sh status
```

## Runtime artifacts

Bootstrap writes ephemeral material under `demo/runtime/`, including:

- Vault init output and the root token
- Checkpoint state under `demo/runtime/checkpoints/`
- kind kubeconfig and Kubernetes reviewer-token material
- Rendered SPIFFE template files
- The generated payments certificate and key
- The performance replica issuer experiment JSON result and raw JWT when that workflow runs
- SPIRE runtime state, join token, bootstrap bundle, Vault upstream token, and generated SVID inspection files when the Docker Compose SPIRE overlay runs
- X.509 test evidence under `demo/runtime/evidence/` when `demo-spire-x509.sh` runs (not committed: it holds short-lived credentials)

`demo/runtime/` is git-ignored and removed by `./scripts/teardown.sh`. Generated TLS files under `demo/config/tls/` are also disposable local artifacts.

## Demo notes

- The X.509 flow uses **Vault PKI** with SPIFFE URI SANs on both sides of the service-to-service exchange. It does not claim native X.509 SVID issuance from the SPIFFE secrets engine.
- The zero-trust mTLS proof is a payment-status response after explicit SPIFFE ID verification on both peers, not another Vault login.
- The JWT flow uses **Vault SPIFFE secrets** for JWT-SVID minting and downstream validation through discovery and JWKS.
- The downstream JWT consumer validates the Vault-minted JWT locally, authorizes business claims, and returns masked relationship insights plus a next-best action.
- The SPIRE setup uses a separate trust domain, `spire.hashibank.demo`, so Vault-native and SPIRE-issued identities do not publish conflicting trust bundles for the same domain.
- In Kubernetes, SPIRE X.509-SVIDs and JWT-SVIDs both log in through **`auth/spire/`**, and both resolve to the same entity. The Docker Compose fallback uses **`auth/spiffe-x509/`** and **`auth/spire-jwt/`**.
- The SPIRE `vault` upstream authority signs SPIRE's X.509 CA only. JWT-SVID signing keys stay in SPIRE, and Vault reads them from the bundle endpoint.
- The SPIRE X.509-SVID-to-Vault auth demo uses the `https_web_bundle` profile to fetch and trust the SPIRE federation bundle, demonstrating proper certificate chain validation.
- Both SPIRE JWT-SVID and X.509-SVID authentication paths to Vault are supported and demonstrated.

## Tear down

```bash
./scripts/teardown.sh
```

## Troubleshooting

- If a local port is already in use, override the host port environment variables before bootstrapping.
- If the pinned Enterprise image tag does not start with your license, set `VAULT_ENTERPRISE_IMAGE` to another Enterprise 2.2.x tag and rerun bootstrap.
- If a SPIRE demo script reports that the overlay is not bootstrapped, run `./scripts/bootstrap.sh spire-k8s` (Kubernetes scenarios) or `./scripts/bootstrap.sh spire` (Docker Compose fallback) first.
- If `spire-k8s` reports a missing port mapping, recreate the kind cluster: `kind delete cluster --name vault-spiffe`, then `./scripts/bootstrap.sh` and `./scripts/bootstrap.sh spire-k8s`.
- If scenario D was interrupted, run `./scripts/demo-identity-at-scale.sh reset`.

## Resources

These links map directly to the features used in the demo:

- [Vault documentation](https://developer.hashicorp.com/vault/docs)
- [Vault Enterprise documentation](https://developer.hashicorp.com/vault/docs/enterprise)
- [PKI secrets engine](https://developer.hashicorp.com/vault/docs/secrets/pki)
- [SPIFFE auth method](https://developer.hashicorp.com/vault/docs/auth/spiffe)
- [SPIFFE secrets engine](https://developer.hashicorp.com/vault/docs/secrets/spiffe)
- [Kubernetes auth method](https://developer.hashicorp.com/vault/docs/auth/kubernetes)
- [Vault Agent auto-auth](https://developer.hashicorp.com/vault/docs/agent-and-proxy/autoauth)
- [Client count](https://developer.hashicorp.com/vault/docs/concepts/client-count)
- [SPIRE Vault upstream authority plugin](https://github.com/spiffe/spire/blob/main/doc/plugin_server_upstreamauthority_vault.md)
- [spiffe-helper](https://github.com/spiffe/spiffe-helper)
- [What is SPIFFE](https://spiffe.io/docs/latest/spiffe-about/overview/)
- [Demo code on GitHub](https://github.com/DarthVaderRC/vault-spiffe)
