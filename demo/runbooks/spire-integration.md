# Runbook: SPIRE and Vault, from attestation to access at scale

**Theme.** SPIRE answers "which workload is this?" through attestation. Vault answers "what may it do?" and brokers the access: database logins, secrets, certificates. The two meet at the SPIFFE ID, and the way you design and manage that ID decides how identity behaves as you scale.

---

## Use case

The fraud-operations team runs three services in Kubernetes: `fraud-scorer`, `fraud-reporter` and `ledger-sync`. SPIRE runs in the same cluster. It attests each node with `k8s_psat` and each pod with the `k8s` workload attestor, then issues X.509-SVIDs and JWT-SVIDs. Vault plays three parts:

- **Root of trust for SPIRE.** SPIRE's intermediate CA is signed by Vault PKI (`spire-pki`). SPIRE server logs in to Vault with its own Kubernetes service account, so no static Vault token is needed.
- **Relying party for SPIRE SVIDs.** One SPIFFE auth mount (`auth/spire`) trusts the SPIRE bundle endpoint and accepts both X.509-SVIDs and JWT-SVIDs. The Vault entity alias is the SPIFFE ID.
- **Access broker.** Vault turns a SPIFFE identity into a dynamic Postgres login, a scoped secret, or a certificate.

Two Vault-only scenarios (C and E) show the same SPIFFE IDs issued by Vault itself, for teams that do not run SPIRE.

## Demo recordings

<!--
GitHub plays a video inline only when it is uploaded as an attachment. To embed:
  1. Open a pull request or issue on this repository.
  2. Drag the .mp4 from media/ into the comment box; GitHub inserts a
     https://github.com/user-attachments/assets/<uuid> URL.
  3. Replace the matching placeholder line below with that URL.
-->

| Scenario | Recording |
|---|---|
| A. Attestation to database access | `media/spire-k8s-x509.mp4` (fallback recording) |
| B. Vault Agent sidecar, no app code | `media/spire-k8s-agent.mp4` |
| C. Vault-minted JWT-SVID | `media/k8s-jwt.mp4` |
| E. Vault PKI X.509-SVID and rotation | `media/k8s-mtls.mp4` |
| D. Identities and entities at scale | `media/identity-at-scale.mp4` |

## Sequence diagrams

In demo order: A, B, C, E, then D.

**A. Attestation to database access**

![SPIRE in Kubernetes: attestation to database access](../../media/sequence-spire-k8s-x509.svg)

**B. Vault Agent sidecar, no app code**

![Vault Agent SPIFFE auto-auth with a SPIRE JWT-SVID](../../media/sequence-spire-k8s-agent.svg)

**C. Vault-minted JWT-SVID (no SPIRE)**

![Vault mints a JWT-SVID that a downstream API verifies through discovery and JWKS](../../media/sequence-k8s-jwt.svg)

**E. Vault PKI X.509-SVID and rotation (no SPIRE)**

![Vault PKI issues X.509-SVIDs for mutual TLS, then rotation keeps one entity](../../media/sequence-k8s-mtls.svg)

**D. Identities and entities at scale**

![Identity and entity management at scale](../../media/sequence-entity-scale.svg)

---

## Pre-flight

Run from the `demo/` directory. Allow about 10 minutes for a cold bootstrap.

```bash
# 1. Clean bootstrap: Vault, kind, Kubernetes auth, Vault-only workloads
./scripts/teardown.sh
./scripts/bootstrap.sh

# 2. SPIRE inside kind, Vault as its upstream root, fraud-ops workloads
./scripts/bootstrap.sh spire-k8s
./scripts/bootstrap.sh spire-k8s-status

# 3. Smoke-test every scenario once with pauses off, then reset
export HASHIBANK_DEMO_NO_PAUSE=1
./scripts/demo-spire-k8s-x509.sh
./scripts/demo-spire-k8s-agent.sh
./scripts/demo-k8s-jwt.sh
./scripts/demo-k8s-mtls.sh
./scripts/demo-identity-at-scale.sh
unset HASHIBANK_DEMO_NO_PAUSE
./scripts/demo-identity-at-scale.sh reset
```

Checks before going live:

- `spire-k8s-status` lists one attested agent (`k8s_psat`) and four registration entries.
- The `fraud-reporter` app log shows `open_fraud_alerts=5` lines: `kubectl -n fraud-ops logs fraud-reporter -c app --tail=3` with `KUBECONFIG=runtime/kind/kubeconfig`.
- Scenario A's X.509-SVID lives 15 minutes. If you stop between `fetch-svid` and `vault-login` for longer than that, rerun from `fetch-svid`.

## Live run (about 24 minutes)

Every scenario pauses after each call. Press `Enter` to advance. Each checkpoint can also be run on its own by name, `status` shows progress, and `reset` clears it.

| Order | Script | Story | Time |
|---|---|---|---|
| A | `./scripts/demo-spire-k8s-x509.sh` | SPIRE attests, Vault brokers database access | 6 min |
| B | `./scripts/demo-spire-k8s-agent.sh` | Vault Agent sidecar: no Vault or SPIFFE code in the app | 5 min |
| C | `./scripts/demo-k8s-jwt.sh` | Vault mints the JWT-SVID itself (no SPIRE) | 3 min |
| E | `./scripts/demo-k8s-mtls.sh` | Vault PKI issues the X.509-SVID (no SPIRE), then rotation | 3 min |
| D | `./scripts/demo-identity-at-scale.sh` | Managing identities and entities at scale | 7 min |

For C and E, skip the config-review commentary to stay in time. Their full talk tracks are in [spiffe-identities.md](./spiffe-identities.md) and [../DEMO_WALKTHROUGH.md](../DEMO_WALKTHROUGH.md).

### A. Attestation to access: `demo-spire-k8s-x509.sh`

| Step | Checkpoint | What appears on screen | Talk track |
|---|---|---|---|
| 1 | `attestation` | The attested agent (`k8s_psat`), the `fraud-scorer` registration entry with `k8s:ns:fraud-ops` and `k8s:sa:fraud-scorer`, and the pod facts from the kubelet. | "SPIRE does not take the workload's word for it. The node proves its cluster with a projected token, and the agent asks the kubelet which pod is calling. The selectors must match before an identity is issued." |
| 2 | `fetch-svid` | The pod fetches an X.509-SVID from the Workload API. The URI SAN carries the SPIFFE ID, valid for 15 minutes. | "No credential was mounted into this pod. It asks the local agent and gets a short-lived certificate whose identity is a SPIFFE ID." |
| 3 | `verify-chain` | Leaf, then SPIRE intermediate, then "HashiBank SPIRE Upstream Root". `openssl verify` returns OK and the bundle root fingerprint equals the Vault `spire-pki` root. | "SPIRE issues, but the root of trust is Vault PKI. Your existing PKI governance, key protection and audit cover SPIRE too. And SPIRE logged in to Vault with its own Kubernetes identity, so there is no long-lived token to rotate." |
| 4 | `vault-login` | `auth/spire` config (bundle endpoint, `https_web_bundle`), the `fraud-ops` role (`ns/fraud-ops/sa/*`), the mTLS login response, and the entity whose alias is the SPIFFE ID. | "Vault trusts the SPIRE bundle, not a pinned certificate, so SPIRE can rotate its CA freely. The certificate is the only credential. Note the entity: its alias is the SPIFFE ID. We come back to that in D." |
| 5 | `database-access` | A dynamic Postgres user (password redacted) and five `fraud_alerts` rows queried from the pod. | "Identity alone does not open a database. Vault turns the SPIFFE identity into a login that exists for 15 minutes and is revoked after. That is the part SPIRE does not do." |

### B. No app code: `demo-spire-k8s-agent.sh`

| Step | Checkpoint | What appears on screen | Talk track |
|---|---|---|---|
| 1 | `sidecars` | Three containers (spiffe-helper, vault-agent, app), the helper config, the Agent `auto_auth "spiffe"` stanza and template, and the app's imports. | "This is how most teams adopt it. The app imports nothing from Vault or SPIFFE. Two sidecars do the work." |
| 2 | `jwt-svid` | spiffe-helper refresh log lines and the JWT-SVID claims: `sub` is the SPIFFE ID, audience `vault-spire-demo`, 60-second life. | "spiffe-helper keeps a fresh JWT-SVID on a memory-only volume. Lifetimes are cut to 60 seconds so you can watch them rotate." |
| 3 | `agent-login` | The `fraud-reporter` role, Agent log lines (`authenticating`, `authentication successful`, `rendered`), one entity for the workload, and the rendered file with the password redacted. | "Vault Agent's SPIFFE auto-auth, new in 2.2.1, logs in with that JWT and renders database credentials to a file. However often it logs in, it is one entity." |
| 4 | `app-output` | The app log: `open_fraud_alerts=5 db_user=v-spire-...` every 10 seconds. | "The app reads a file and queries Postgres. That is all it knows." |
| 5 | `rotation` | A new JWT-SVID, the Agent re-authenticating and re-rendering, the app switching to a new database user, and `pod_restarts: 0`. | "Everything rotated: the SVID, the Vault token, the database user. The old login was revoked. The app never restarted and never noticed." |

### D. Identities and entities at scale: `demo-identity-at-scale.sh`

Each checkpoint answers a question architects ask once workload identity grows.

| Step | Checkpoint | What appears on screen | Talk track |
|---|---|---|---|
| 1 | `x509-patterns` | A three-row table: Vault PKI issuing SVIDs adds 1 entity for 3 logins and 3 certificates; Vault as SPIRE's root adds 1 entity (SPIRE server) for every workload SPIRE serves; SPIRE SVID login adds 1 entity per SPIFFE ID. | "Entities come from logins, never from certificates. If SPIRE only uses Vault as its root, Vault sees one entity. Workloads count only when they log in to Vault for access." |
| 2 | `id-design` | ledger-sync scaled to 5. Per-service ID: 5 logins, 1 entity. Per-pod IDs (`k8s:pod-uid`): 5 logins, 5 entities. | "Same workload, same traffic, five times the entities. Name the service, not the replica. Per-replica attribution belongs in the audit log and the SVID serial number." |
| 3 | `front-doors` | fraud-scorer logs in through `auth/spire` and `auth/kubernetes` and gets two entities. After `identity/entity/merge` both logins land on the named entity with two aliases. | "One workload, two auth methods, two entities and two clients. Merging fixes it after the fact. The better fix is onboarding: create the entity and an alias for every front door before the first login." |
| 4 | `policy-at-scale` | One role (`ns/fraud-ops/sa/*`), one templated policy (`kv/data/apps/{{identity.entity.name}}/*`), one group. A matrix: each workload reads its own path, is denied the other's, and only group members get database access. | "No role or policy per workload. Access follows the entity name and group membership. Onboarding a new service is a registration entry plus a named entity." |
| 5 | `lifecycle` | Scale down: the five per-pod entities remain. A hygiene job compares Vault aliases with SPIRE entries, finds them stale, and deletes them. Then the activity export for the month. | "Entities do not expire. Treat SPIRE's registration entries as the source of truth and clean up on a schedule. Cleanup keeps identity manageable, but clients already recorded this month stay counted. The export can lag up to 20 minutes, so recent logins may not show yet." |

Background facts for Q&A:

- A Vault client is a unique entity per auth mount alias and namespace. Batch tokens count like service tokens. Clusters do not deduplicate with each other.
- Pre-created aliases are matched at login (verified on 2.2.2). Templated policies and group policies apply to batch tokens.
- `workload_id_patterns` supports a trailing `*` (prefix match) and `+` (one path segment).

## Backup plan

- Each scenario has a VHS fallback recording in `media/` (see the table above). To re-record after changing a scenario, run `python3 demo/recordings/generate_tapes.py` (update its pause counts first if calls were added or removed), then `demo/recordings/record.sh [tape ...]` from the repository root. Each tape holds every pause for 8 seconds, so pause the video to talk longer.
- `./scripts/<scenario>.sh status` shows completed checkpoints. Any checkpoint can be replayed by name.
- If SPIRE misbehaves, `./scripts/bootstrap.sh spire-k8s` is safe to rerun. It restarts `fraud-reporter` and keeps entries and entities.
- If scenario D was interrupted, `./scripts/demo-identity-at-scale.sh reset` restores the baseline: ledger-sync at 1 replica, no per-pod entries or entities, fraud-scorer with one front door.
- The Docker Compose SPIRE overlay (`./scripts/bootstrap.sh spire`, then `demo-spire-x509.sh`, `demo-spire-jwt.sh`, `demo-spire-upstreamauthority.sh`) runs alongside kind as a second fallback.
- For the performance replica and DR `iss` question, `./scripts/perf-repl-spiffe-issuer.sh` shows the replica minting with its own cluster address when `jwt_issuer_url` is not set.
