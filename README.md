![HashiCorp Vault + SPIFFE](./media/vault-spiffe-header-image.png)

# SPIFFE with HashiCorp Vault Demo

This repository contains a runnable local HashiBank demo that shows how **HashiCorp Vault** can act as a control plane for SPIFFE-aligned workload identity. It pairs a single Vault Enterprise cluster in Docker Compose with a local `kind` cluster for Kubernetes workloads. SPIRE runs inside that cluster with Vault as its upstream root. The lab requires **Vault Enterprise** because the SPIFFE auth and SPIFFE secrets engine features used here are Enterprise features.

For the presenter runbook (pre-flight, step-by-step talk track and backup plan for scenarios A to F, about 27 minutes), use [demo/runbooks/workload-identity.md](./demo/runbooks/workload-identity.md).

For a GitHub Pages-ready architecture guide, open [docs/index.html](./docs/index.html).

## The demo includes the following scenarios

Six scenarios, in demo order. A, B and D use SPIRE inside the kind cluster. C, E and F are Vault-only: Vault issues the identity or the credential itself, starting from Kubernetes auth.

| | Scenario | Script | Story |
| --- | --- | --- | --- |
| A | Attestation to database access | `demo-spire-k8s-x509.sh` | SPIRE attests the node and pod, the X.509-SVID chains to the Vault `spire-pki` root, an mTLS login to Vault, dynamic Postgres credentials |
| B | Vault Agent sidecar, no app code | `demo-spire-k8s-agent.sh` | spiffe-helper and Vault Agent SPIFFE auto-auth as sidecars; a direct JWT-SVID login; everything rotates and the app does not notice |
| C | Vault issues a JWT-SVID | `demo-k8s-jwt.sh` | Kubernetes auth, a JWT-SVID with business claims, validation by a downstream API through discovery and JWKS |
| E | Vault PKI X.509-SVIDs for mutual TLS | `demo-k8s-mtls.sh` | Kubernetes auth, Vault PKI certificates with SPIFFE URI SANs on both peers, mutual SPIFFE ID checks, rotation with one entity |
| D | Identities and entities at scale | `demo-identity-at-scale.sh` | Which X.509 pattern creates entities, SPIFFE ID design, duplicate entities, templated policy and groups, lifecycle and cleanup |
| F | Just-in-time database credentials | `demo-k8s-jit.sh` | Kubernetes auth, a Postgres user created on demand, used, then revoked so the credential stops working |

What ties them together:

- SPIRE (A, B, D) attests workloads with `k8s_psat` node attestation and the `k8s` workload attestor. Vault PKI (`spire-pki`) is SPIRE's upstream root, and SPIRE server logs in to Vault with Kubernetes auth, not a static token. One Vault SPIFFE auth mount, `auth/spire`, accepts both X.509-SVIDs and JWT-SVIDs from SPIRE.
- The Vault-only scenarios use different identity artifacts on purpose. E uses a PKI-issued X.509 certificate with a SPIFFE URI SAN because the destination protocol is mTLS. C uses a Vault-minted JWT-SVID because the destination is a downstream verifier using discovery and JWKS. This is protocol fit, not a blanket recommendation.

An obvious follow-on pattern is exchanging a Vault-minted JWT-SVID for cloud credentials through web identity federation, but this repository keeps that as a deferred extension instead of pretending the local lab implements it today.

## Demo architecture

![Demo architecture: Vault and Postgres in Docker Compose, SPIRE and the workloads in a kind cluster](./media/demo-architecture.svg)

Regenerate it with `python3 media/architecture_diagram.py`.

## Repository layout

| Path | Purpose |
| --- | --- |
| `README.md` | Repository overview, setup, and operator runbook |
| `docs/` | GitHub Pages-ready architecture site, living spec, and local publishing notes |
| `demo/runbooks/workload-identity.md` | Presenter runbook: pre-flight, step-by-step talk track for A to F, backup plan |
| `demo/recordings/` | VHS tapes for the fallback videos in `media/`; regenerate with `generate_tapes.py`, record with `record.sh` (needs `brew install vhs`) |
| `demo/kind/manifests/spire/` | SPIRE server and agent for the kind cluster (kustomize) |
| `demo/` | Docker Compose lab, kind cluster assets, bootstrap scripts, Python scenario runners, and demo apps |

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
postgres         -> 127.0.0.1:15432 (loopback only, reached by pods through host.docker.internal)
```

Override the host ports with:

```bash
export HASHIBANK_VAULT_HOST_PORT=18200
export HASHIBANK_VAULT_PERF_HOST_PORT=19200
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

Scenarios A, B and D run after `./scripts/bootstrap.sh spire-k8s`.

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
- The JWT-SVID claims kept fresh on a memory-backed volume, and a direct `curl` login to `auth/spire` with that JWT-SVID, to show what Agent automates
- Agent log lines for each login and template render, and one entity for the workload
- The app querying Postgres with the rendered credentials
- A full rotation: new JWT-SVID, Agent re-login, new database user, no restart

The JWT-SVID and the Vault token both live 60 seconds so the rotation shows on screen.

### Scenario C: cross-network API authentication using JWT-SVID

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

### Scenario E: zero-trust mTLS between Kubernetes microservices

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

### Scenario F: just-in-time dynamic database credentials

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

`demo/runtime/` is git-ignored and removed by `./scripts/teardown.sh`. Generated TLS files under `demo/config/tls/` are also disposable local artifacts.

## Demo notes

- The X.509 flow uses **Vault PKI** with SPIFFE URI SANs on both sides of the service-to-service exchange. It does not claim native X.509 SVID issuance from the SPIFFE secrets engine.
- The zero-trust mTLS proof is a payment-status response after explicit SPIFFE ID verification on both peers, not another Vault login.
- The JWT flow uses **Vault SPIFFE secrets** for JWT-SVID minting and downstream validation through discovery and JWKS.
- The downstream JWT consumer validates the Vault-minted JWT locally, authorizes business claims, and returns masked relationship insights plus a next-best action.
- The SPIRE setup uses a separate trust domain, `spire.hashibank.demo`, so Vault-native and SPIRE-issued identities do not publish conflicting trust bundles for the same domain.
- SPIRE X.509-SVIDs and JWT-SVIDs both log in through **`auth/spire/`**, and both resolve to the same entity.
- The SPIRE `vault` upstream authority signs SPIRE's X.509 CA only. JWT-SVID signing keys stay in SPIRE, and Vault reads them from the bundle endpoint.
- `auth/spire/` uses the `https_web_bundle` profile to fetch and trust the SPIRE bundle, so SPIRE can rotate its CA without a Vault change.

## Tear down

```bash
./scripts/teardown.sh
```

## Troubleshooting

- If a local port is already in use, override the host port environment variables before bootstrapping.
- If the pinned Enterprise image tag does not start with your license, set `VAULT_ENTERPRISE_IMAGE` to another Enterprise 2.2.x tag and rerun bootstrap.
- If a SPIRE scenario (A, B or D) reports that SPIRE is not bootstrapped, run `./scripts/bootstrap.sh spire-k8s` first.
- If `spire-k8s` reports a missing port mapping, recreate the kind cluster: `kind delete cluster --name vault-spiffe`, then `./scripts/bootstrap.sh` and `./scripts/bootstrap.sh spire-k8s`.
- If scenario D was interrupted, run `./scripts/demo-identity-at-scale.sh reset`.
- If scenario F reports that its lease is already revoked, run `./scripts/demo-k8s-jit.sh reset`.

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
