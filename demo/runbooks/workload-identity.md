# Runbook: workload identity with SPIFFE, SPIRE and Vault

**Theme.** SPIRE answers "which workload is this?" through attestation. Vault answers "what may it do?" and brokers the access: database logins, secrets, certificates. The two meet at the SPIFFE ID, and the way you design and manage that ID decides how identity behaves as you scale.

---

## Use case

The fraud-operations team runs three services in Kubernetes: `fraud-scorer`, `fraud-reporter` and `ledger-sync`. SPIRE runs in the same cluster. It attests each node with `k8s_psat` and each pod with the `k8s` workload attestor, then issues X.509-SVIDs and JWT-SVIDs. Vault plays three parts:

- **Root of trust for SPIRE.** SPIRE's intermediate CA is signed by Vault PKI (`spire-pki`). SPIRE server logs in to Vault with its own Kubernetes service account, so no static Vault token is needed.
- **Relying party for SPIRE SVIDs.** One SPIFFE auth mount (`auth/spire`) trusts the SPIRE bundle endpoint and accepts both X.509-SVIDs and JWT-SVIDs. The Vault entity alias is the SPIFFE ID.
- **Access broker.** Vault turns a SPIFFE identity into a dynamic Postgres login, a scoped secret, or a certificate.

Three Vault-only scenarios show the same ideas for teams that do not run SPIRE. Each starts from the identity Kubernetes already gives every pod:

- **C.** The `relationship-assistant` workload (an AI agent in the story) gets a JWT-SVID from Vault with business claims, and a downstream insights API validates it through Vault's OIDC discovery and JWKS endpoints.
- **E.** `payments-api` and `mtls-backend` get X.509-SVIDs from Vault PKI and check each other's SPIFFE IDs over mutual TLS before any payment data is returned.
- **F.** `relationship-assistant` gets a just-in-time Postgres login from Vault, uses it, and has it revoked on demand, so a leaked credential is useless.

Two trust domains keep the stories apart: `spire.hashibank.demo` for identities SPIRE issues (A, B, D) and `hashibank.demo` for identities Vault issues (C, E).

| | X.509-SVID | JWT-SVID |
|---|---|---|
| Presented in | The TLS handshake (mutual TLS) | An HTTP `Authorization: Bearer` header |
| Lifetime in this demo | 15 minutes (A), 8 hours (E) | 60 seconds (B), 15 minutes (C) |
| Suits | Service-to-service mutual TLS | API calls, crossing proxies and networks |
| Vault login | `auth/spire` over mTLS (A) | `auth/spire` with a bearer token (B) |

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
| A. Attestation to database access | `media/scenario-a-spire-k8s-x509.mp4` (fallback recording) |
| B. Vault Agent sidecar, no app code | `media/scenario-b-spire-k8s-agent.mp4` |
| C. Vault-minted JWT-SVID | `media/scenario-c-k8s-jwt.mp4` |
| E. Vault PKI X.509-SVID and rotation | `media/scenario-e-k8s-mtls.mp4` |
| D. Identities and entities at scale | `media/scenario-d-identity-at-scale.mp4` |
| F. Just-in-time database credentials | `media/scenario-f-k8s-jit.mp4` |

## Sequence diagrams

In demo order: A, B, C, E, D, then F.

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

**F. Just-in-time database credentials (no SPIRE)**

![Just-in-time dynamic database credentials](../../media/sequence-k8s-jit.svg)

---

## Pre-flight

Run from the `demo/` directory. Allow about 10 minutes for a cold bootstrap.

```bash
# 1. Clean bootstrap: Vault, kind, Kubernetes auth, Vault-only workloads
#    (needs license.hclic at the repository root: Vault Enterprise features)
./scripts/teardown.sh
./scripts/bootstrap.sh
./scripts/bootstrap.sh review     # optional: page through the Vault and Kubernetes config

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
./scripts/demo-k8s-jit.sh
unset HASHIBANK_DEMO_NO_PAUSE
./scripts/demo-identity-at-scale.sh reset
./scripts/demo-k8s-jit.sh reset
```

Checks before going live:

- `spire-k8s-status` lists one attested agent (`k8s_psat`) and four registration entries.
- The `fraud-reporter` app log shows `open_fraud_alerts=5` lines: `kubectl -n fraud-ops logs fraud-reporter -c app --tail=3` with `KUBECONFIG=runtime/kind/kubeconfig`.
- Scenario A's X.509-SVID lives 15 minutes. If you stop between `fetch-svid` and `vault-login` for longer than that, rerun from `fetch-svid`.

## Live run (about 27 minutes)

Every scenario pauses before each call. Press `Enter` to advance. Each checkpoint can also be run on its own by name, `status` shows progress, and `reset` clears it.

Every scenario is scripted for tell-show-tell. The narration lives only in this runbook; the screen shows nothing but numbered headings, commands and output.

- The script prints a numbered heading for each call (`=== 1.2 Registration entry for fraud-scorer ===`). The step numbers in the tables below match it.
- At each `Press Enter to continue...` prompt, the next step is the one after the number you just saw. Say its **Tell (before)**, then press `Enter`.
- While the output is on screen, **Show**: point at what the table names.
- Then say its **Tell (after)** before moving on.
- Each checkpoint has an opening line. Say it at the prompt before the checkpoint's first step.

| Order | Script | Story | Time |
|---|---|---|---|
| A | `./scripts/demo-spire-k8s-x509.sh` | SPIRE attests, Vault brokers database access | 6 min |
| B | `./scripts/demo-spire-k8s-agent.sh` | Vault Agent sidecar: no Vault or SPIFFE code in the app | 5 min |
| C | `./scripts/demo-k8s-jwt.sh` | Vault mints the JWT-SVID itself (no SPIRE) | 3 min |
| E | `./scripts/demo-k8s-mtls.sh` | Vault PKI issues the X.509-SVID (no SPIRE), then rotation | 3 min |
| D | `./scripts/demo-identity-at-scale.sh` | Managing identities and entities at scale | 7 min |
| F | `./scripts/demo-k8s-jit.sh` | Just-in-time database credentials, revoked on demand (no SPIRE) | 3 min |

C, E and F open with configuration reads (roles and service accounts). The tables mark them *(config)*: press `Enter` through them quickly to stay in time.

### A. Attestation to access: `demo-spire-k8s-x509.sh`

15 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it.

**Checkpoint 1: Node and workload attestation** (`attestation`)
Opening line: "Before SPIRE issues an identity, it checks two things: which node the agent runs on, and which pod is asking."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 | "First, the nodes SPIRE has attested." | `spire-server agent list`: one agent, attested with `k8s_psat`. Its SPIFFE ID ends with the node's UID. | "The node proved which cluster it belongs to with a projected service account token, which Kubernetes signs. SPIRE does not take the agent's word for it." |
| 1.2 | "Now the registration entry: the rule for who gets the fraud-scorer identity." | `spire-server entry show`: SPIFFE ID, Parent ID `.../k8s/vault-spiffe/nodes`, selectors `k8s:ns:fraud-ops` and `k8s:sa:fraud-scorer`. | "Two gates. The **Parent ID** says which agents may issue this identity. Here it is a node alias that every agent attested in cluster `vault-spiffe` receives, so the pod can run on any node, and no node outside the cluster ever receives this entry. For sensitive workloads you narrow the alias, for example to one node pool, which limits what a compromised node could obtain. The **selectors** say which pod gets it: namespace `fraud-ops`, service account `fraud-scorer`." |
| 1.3 | "And what Kubernetes itself says about the pod." | `kubectl get pod`: the pod's namespace, service account and node. | "These are the facts the agent checks with the kubelet when the pod asks. They match the selectors, so the identity will be issued." |

**Checkpoint 2: X.509-SVID from the Workload API** (`fetch-svid`)
Opening line: "The pod has no credentials mounted. It asks the SPIRE agent on its node for an identity."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 | "The pod calls the local agent over a Unix socket." | `spire-agent api fetch x509` from inside the pod. | "The agent attested the caller and returned a certificate, its key and the trust bundle." |
| 2.2 | "Let's look inside that certificate." | `openssl x509`: the URI SAN carries the SPIFFE ID, valid for 15 minutes. | "The identity is the SPIFFE ID in the certificate, not a hostname. It is short-lived, and SPIRE renews it for workloads that stay connected." |

If you stay on checkpoint 2 for more than 15 minutes, rerun `fetch-svid` before `vault-login`.

**Checkpoint 3: Trust chain to the Vault root** (`verify-chain`)
Opening line: "SPIRE issued the certificate, but which root does it chain to? Let's follow the chain up to Vault."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 | "The certificates the pod received." | The leaf, then the SPIRE intermediate. | "SPIRE signs workload certificates with an intermediate CA." |
| 3.2 | "Check the chain against SPIRE's trust bundle." | `openssl verify` returns OK. | "The chain is valid." |
| 3.3 | "Now the root at the top of SPIRE's bundle." | Subject "HashiBank SPIRE Upstream Root" and its fingerprint. | "Remember this fingerprint." |
| 3.4 | "And the root that Vault PKI holds." | The same subject and fingerprint, read from Vault's `spire-pki` mount. | "Same root. SPIRE issues, but the root of trust is Vault PKI, so your existing PKI governance, key protection and audit cover SPIRE too." |
| 3.5 | "The script confirms the match." | `chain_verified: true`, `root_matches_vault_spire_pki: true`. | "Vault signed SPIRE's intermediate. SPIRE server logged in to Vault with its own Kubernetes identity to get it, so there is no long-lived token to rotate." |

**Checkpoint 4: Vault login with the X.509-SVID** (`vault-login`)
Opening line: "Now fraud-scorer logs in to Vault with that certificate over mutual TLS. No password and no token: the SVID is the credential."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "First, how Vault trusts SPIRE." | The SPIFFE auth method's configuration: trust domain, `https_web_bundle` profile, bundle endpoint, last fetch time. | "Vault trusts the SPIRE bundle, not a pinned certificate. It refreshes the bundle, so SPIRE can rotate its CA without any Vault change." |
| 4.2 | "Then which SPIFFE IDs may log in, and what they get." | The `fraud-ops` role: `workload_id_patterns` `ns/fraud-ops/sa/*` and its policies. | "One role covers every service account in the namespace. You don't write a role per workload." |
| 4.3 | "Now the login itself, from inside the pod." | The login response: policies, a 15-minute lease, the entity ID and SPIFFE ID metadata. Token values are redacted. | "The certificate was the only credential. Vault returned a token with the role's policies." |
| 4.4 | "Every login lands on a Vault entity. Here is this one." | One alias whose name is the SPIFFE ID, on the SPIFFE auth mount. | "The alias name is the SPIFFE ID. One SPIFFE ID on one auth mount is one entity, and one client. Demo D builds on this." |

**Checkpoint 5: Dynamic Postgres credentials** (`database-access`)
Opening line: "An identity alone does not open a database. Vault turns it into a short-lived database login."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 5.1 | "The pod asks Vault for database credentials." | `database/creds/fraud-readonly`: a new `v-spire-...` user with a 15-minute lease. The password is redacted. | "This user did not exist a second ago. Vault created it for this identity and revokes it when the lease ends." |
| 5.2 | "And uses it to query the fraud data." | Five `fraud_alerts` rows, queried from the pod with that user. | "From attestation to data, with no long-lived secret ever placed in the pod. That last step, turning identity into access, is the part SPIRE does not do." |

### B. No app code: `demo-spire-k8s-agent.sh`

15 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it.

**Checkpoint 1: Pod anatomy: helper, agent, app** (`sidecars`)
Opening line: "This is how most teams adopt workload identity: the application changes nothing. Two sidecars do the work."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 | "First, what runs in the fraud-reporter pod." | Three containers: `spiffe-helper`, `vault-agent` and `app`. | "One pod, one SPIFFE identity, three containers. Only the app is ours." |
| 1.2 | "The first sidecar talks to SPIRE." | The spiffe-helper config: agent socket, a JWT-SVID for audience `vault-spire-demo`, written to `jwt_svid.token`. | "spiffe-helper keeps a fresh JWT-SVID in a file on a memory-only volume shared inside the pod." |
| 1.3 | "The second sidecar talks to Vault." | The Vault Agent `auto_auth` stanza: method `spiffe`, `type = "jwt"`, `svid_token_file`, role `fraud-reporter`. Then a template that renders `database/creds/fraud-readonly` to `db.json`. | "Vault Agent's SPIFFE auto-auth, new in 2.2.1, logs in with that file. The template turns the login into database credentials on disk." |
| 1.4 | "And the application itself." | The app's imports: `json`, `time`, `datetime`, `psycopg`. It reads `/var/run/app-secrets/db.json`. | "No Vault SDK, no SPIFFE library. The app reads a file and connects to Postgres." |

**Checkpoint 2: JWT-SVID kept on a shared volume** (`jwt-svid`)
Opening line: "Let's watch the identity side first."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 | "spiffe-helper's log." | `JWT SVID updated` lines about every 30 seconds. | "The demo cuts the lifetime to 60 seconds, so the helper refreshes at half-life, about every 30 seconds. In production you would use minutes, not seconds." |
| 2.2 | "What's inside the token, read from the Vault Agent container." | Claims: `sub` is the SPIFFE ID `.../ns/fraud-ops/sa/fraud-reporter`, audience `vault-spire-demo`, a 60-second lifetime. | "The subject is the workload's SPIFFE ID. The audience pins it to Vault, so the token is useless anywhere else." |
| 2.3 | "Before Agent does it for us, log in with that token by hand." | A plain `curl` to `auth/spire/login` with the JWT-SVID as a bearer token: a 60-second service token (redacted), policy `access-spire-demo`, the SPIFFE ID and the entity ID. | "That is the whole protocol: a bearer token, one HTTP call. Any app can do it. Vault Agent just does it for you, and keeps doing it as the token rotates." |

**Checkpoint 3: Vault Agent SPIFFE auto-auth** (`agent-login`)
Opening line: "Now the Vault side: Vault Agent logs in with that JWT-SVID."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 | "The Vault role the sidecar logs in to." | Role `fraud-reporter`: `workload_id_patterns` `ns/fraud-ops/sa/fraud-reporter`, a 1-minute service token, policy `access-spire-demo`. | "This role admits exactly one SPIFFE ID. The token is short on purpose, so you can watch it renew." |
| 3.2 | "Vault Agent's log." | `authenticating`, `authentication successful`, `rendered ... db.json`, then re-authentication when the token ends and when the SVID file changes. | "Agent logs in again on its own, both when its token expires and when spiffe-helper writes a new SVID." |
| 3.3 | "How many entities does all that logging in create?" | One entity, `fraud-reporter`, whose alias is the SPIFFE ID. | "One. However often the agent logs in, it is one entity and one client." |
| 3.4 | "The file the app reads." | `db.json`: a `v-spire-...` username, the password redacted, and the lease ID. | "Dynamic database credentials, rendered for the app." |

**Checkpoint 4: The app reads a file** (`app-output`)
Opening line: "What does the app see?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "The app's own log." | `open_fraud_alerts=5 db_user=v-spire-...` every 10 seconds, with the user already changing at least once. | "The app reads a file and queries Postgres. That is all it knows." |

After 4.1 the screen shows "Waiting for the next rotation..." and holds for up to a minute before the next prompt. Use the time: "Everything here expires within a minute: the SVID, the Vault token, the database user. Let's watch them all rotate."

**Checkpoint 5: Everything rotates, the app does not notice** (`rotation`)
Opening line: "A full rotation just happened. Let's prove it."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 5.1 | "A new JWT-SVID." | The same `sub`, a new issue time, another 60 seconds. | "Same identity, new credential." |
| 5.2 | "Vault Agent picked it up." | Agent log lines from the last few seconds: re-authenticating, then `rendered ... db.json`. | "A new Vault token and new database credentials. With a service token, Vault revokes the old database user when its token expires." |
| 5.3 | "And the app?" | The app log switching from one `db_user` to a new one. | "The app moved to the new user on its next read. No restart, no code change." |
| 5.4 | "To sum up." | `jwt_rotated: true`, the database user before and after, `pod_restarts: 0`. | "Everything rotated: the SVID, the Vault token, the database user. The app never restarted and never noticed." |

### C. Vault-minted JWT-SVID, no SPIRE: `demo-k8s-jwt.sh`

7 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it.

**Checkpoint 1: Kubernetes auth login** (`kubernetes-login`)
Opening line: "Now a team without SPIRE. Vault issues the SPIFFE identity itself, starting from the identity Kubernetes already gives every pod."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 *(config)* | "The Vault role for the relationship-assistant workload." | Kubernetes auth role: service account `relationship-assistant` in namespace `assistants`, 15-minute batch token, two policies. | "Only that service account in that namespace can use this role." |
| 1.2 | "The pod logs in with its service account token." | The login response: policies, a 15-minute batch token (redacted), the entity ID. | "No static secret. The pod's platform identity became a short-lived Vault token." |

**Checkpoint 2: Vault JWT-SVID mint** (`mint-jwt`)
Opening line: "With that token, the workload asks Vault for a JWT-SVID to call another service."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 *(config)* | "The SPIFFE secrets engine role that shapes the token." | Role `relationship-assistant-k8s`: a claims template that builds the SPIFFE ID from the Kubernetes namespace and service account, a 900-second TTL. | "The SPIFFE ID is not typed in. Vault builds it from what it verified at login." |
| 2.2 | "Mint a JWT-SVID for the insights API." | The mint response with the signed token. | "Vault signed it with its own key. The audience is the API that will receive it." |
| 2.3 | "Decoded, here is what the API will see." | Claims: `sub` `spiffe://hashibank.demo/ns/assistants/sa/relationship-assistant`, audience `relationship-insights-api`, `iss` Vault's SPIFFE issuer, plus `bank`, `application`, `line_of_business`, `environment`, `customer_data_domain`. | "Not just who the workload is, but what kind of workload it is. The API can authorize on business context, not only on the name." |

**Checkpoint 3: OIDC discovery and JWKS** (`fetch-discovery`)
Opening line: "How does the receiving service trust this token without calling Vault on every request?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 | "Vault publishes a standard discovery document." | `issuer` and `jwks_uri` under `/v1/spiffe`. | "The same OIDC discovery any JWT library already understands." |
| 3.2 | "And the public keys." | The JWKS: two RSA signing keys. | "The verifier fetches these once and caches them. Two keys means Vault can rotate its signing key without breaking verifiers." |

**Checkpoint 4: Protected JWT consumer call** (`call-consumer`)
Opening line: "Now the workload calls the API with its JWT-SVID."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "The call, with the token as a bearer header." | The API response: `validated_claims`, masked relationship insights, and a next-best action. | "The API checked the signature against Vault's keys, checked the claims, and returned protected data. No shared secret between the two services." |

### E. Vault PKI X.509-SVID and rotation, no SPIRE: `demo-k8s-mtls.sh`

13 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it.

**Checkpoint 1: Kubernetes auth login** (`kubernetes-login`)
Opening line: "Same starting point as C, but this time Vault issues an X.509-SVID, so two services can use mutual TLS."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 *(config)* | "The Vault role for payments-api." | Kubernetes auth role: service account `payments-api` in namespace `payments`, 15-minute batch token. | "Bound to one service account in one namespace." |
| 1.2 *(config)* | "The service account it binds to." | The `payments-api` service account object. | "This is the identity Kubernetes already gave the pod." |
| 1.3 | "The pod logs in." | The login response: policy `identity-payments-k8s-issuer`, token redacted, the entity ID. | "A short-lived Vault token that may only issue this workload's certificate." |

**Checkpoint 2: Frontend X.509-SVID issue** (`issue-certificate`)
Opening line: "payments-api asks Vault PKI for a certificate that carries its SPIFFE ID."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 *(config)* | "The PKI role." | `allowed_uri_sans` is exactly `spiffe://hashibank.demo/ns/payments/sa/payments-api`, `max_ttl` 8h. | "The role allows one SPIFFE ID and nothing else, so a compromised pod cannot ask for another service's identity." |
| 2.2 | "Issue the certificate from inside the pod." | The issue response: certificate, CA chain and serial number. The private key is redacted. | "Vault PKI issued it on request. No certificate request process, no ticket." |
| 2.3 | "Inside the certificate." | Issuer "HashiBank Demo SPIFFE Root", valid 8 hours, URI SAN `spiffe://hashibank.demo/ns/payments/sa/payments-api`, client and server usage. | "An X.509-SVID: the SPIFFE ID is in the URI SAN, exactly as SPIRE would issue it." |

**Checkpoint 3: Backend X.509-SVID inspection** (`inspect-backend-identity`)
Opening line: "The backend got its certificate the same way when it started."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 *(config)* | "The backend's Vault role." | Kubernetes auth role for `mtls-backend`. | "Same pattern, different service account." |
| 3.2 *(config)* | "Its PKI role." | `allowed_uri_sans` is exactly the backend's SPIFFE ID. | "One role, one identity." |
| 3.3 *(config)* | "Its service account." | The `mtls-backend` service account object. | |
| 3.4 | "The backend's certificate." | Subject `mtls-backend.payments.svc.cluster.local`, the same SPIFFE root, client and server usage. | "Both sides now hold Vault-issued SVIDs from the same root." |
| 3.5 | "The raw certificate, for completeness." | The PEM block. | Move on quickly. |

**Checkpoint 4: Zero-trust mTLS API request** (`mtls-request`)
Opening line: "Now payments-api calls the backend over mutual TLS."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "Both sides present certificates, and each checks the other's SPIFFE ID." | The client code, then the response: "Zero-trust mTLS peer authorized", the server's and the caller's SPIFFE IDs, and the payment status. | "The backend authorized the caller by its SPIFFE ID, and the caller checked it reached the right backend. No API keys, no shared secret." |

**Checkpoint 5: Certificate rotation, same single entity** (`rotation`)
Opening line: "Certificates are short-lived, so they rotate constantly. What does that do to Vault's identity count?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 5.1 | "Log in and reissue the certificate three times." | Three serial numbers, each issued after a login with the same entity ID. | "Three certificates, three serials, one login identity." |
| 5.2 | "Count the entities." | `certificates_issued: 3`, `distinct_login_entities: 1`, `entity_unchanged: true`, and the total entity count the same before and after. | "Many certificates, one Vault entity. The entity comes from the login, not from PKI, so certificate rotation never adds clients. That leads into demo D." |

### D. Identities and entities at scale: `demo-identity-at-scale.sh`

15 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it. Each checkpoint answers a question architects ask once workload identity grows. Run `./scripts/demo-identity-at-scale.sh reset` before and after.

**Checkpoint 1: Which X.509 pattern creates entities?** (`x509-patterns`)
Opening line: "We've seen three ways to use X.509 with Vault. Which of them create Vault entities, and so clients?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 | "The script runs all three patterns and counts entities." | Three rows. Vault PKI issuing SVIDs: 3 logins and 3 certificates, 1 entity. Vault as SPIRE's root: 3 workload identities, 1 entity, which is SPIRE server. SPIRE SVID login: 3 logins, 1 entity. | "Entities come from logins, never from certificates. If SPIRE only uses Vault as its root, Vault sees one entity. Workloads count only when they log in to Vault for access, and then it is one entity per SPIFFE ID per auth mount." |

**Checkpoint 2: SPIFFE ID design sets entity cardinality** (`id-design`)
Opening line: "How you design SPIFFE IDs decides how many entities you get. Same workload, two designs."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 | "Scale ledger-sync to five replicas." | The rollout to 5 replicas. | |
| 2.2 | "Design 1: one SPIFFE ID for the service. All five log in." | Five pods, one SPIFFE ID, all on entity `ledger-sync`. | "Five replicas, one entity." |
| 2.3 | "Design 2: a registration entry per pod." | Five entries, each with its own pod name in the SPIFFE ID and a `k8s:pod-uid` selector. | "This is what happens if you name the replica instead of the service." |
| 2.4 | "The same five replicas log in again." | Five SPIFFE IDs, five different entities. | "Same traffic, five entities." |
| 2.5 | "Side by side." | Per service: 1 SPIFFE ID, 1 entity. Per pod: 5 SPIFFE IDs, 5 entities. | "Each entity that logs in counts as one client for the month, so this is also the client difference. Name the service, not the replica. Per-replica attribution belongs in audit logs and SVID serial numbers. The exception is workloads that act on their own, such as AI agents: give each instance its own ID on purpose." |

**Checkpoint 3: One workload, two auth methods** (`front-doors`)
Opening line: "Duplicate entities also come from a workload using two auth methods."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 | "fraud-scorer logs in with its SPIRE SVID and with its Kubernetes token." | Two logins, two different entity IDs: `fraud-scorer` and an unnamed `entity_...`. | "One workload, two front doors, two entities, two clients." |
| 3.2 | "Fold the duplicate into the named entity." | `identity/entity/merge`: the unnamed entity merged into `fraud-scorer`. | "Merging fixes it after the fact." |
| 3.3 | "Both logins again." | Both resolve to `fraud-scorer`, with one alias per auth mount and metadata `team`, `env`, `service`. | "Both entity IDs are already in this month's activity log, so merging doesn't undo this month's count. Prevent it instead: onboarding creates the entity and an alias for every front door before the first login." |

**Checkpoint 4: One role, one templated policy, one group** (`policy-at-scale`)
Opening line: "Now authorization. Does every new workload need its own role and policy?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "One role, one policy, one group for the whole namespace." | Role `fraud-ops` with `ns/fraud-ops/sa/*`; policy `fraud-ops-apps` on `kv/data/apps/{{identity.entity.name}}/*`; group `fraud-ops-db-readers` with fraud-reporter and fraud-scorer. | "The policy path is filled in from the caller's entity name." |
| 4.2 | "Two workloads try each other's secrets and the database." | A matrix: each reads its own path and is denied the other's; only fraud-scorer, the group member, gets database credentials. | "No role or policy per workload. Access follows the entity name and group membership. Onboarding a new fraud-ops service is a SPIRE registration entry and a named entity, plus group membership if it needs shared access. No new auth role, no new policy." |

**Checkpoint 5: Entities do not expire** (`lifecycle`)
Opening line: "Finally, lifecycle. What happens to entities when workloads go away?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 5.1 | "Scale ledger-sync back to one; the per-pod entries go." | The scale-down. | |
| 5.2 | "Does Vault forget them?" | The five per-pod entities, still in Vault. | "No. Vault entities do not expire." |
| 5.3 | "A hygiene job compares Vault with SPIRE." | 4 registered SPIFFE IDs, 5 stale entities. | "SPIRE's registration entries are the source of truth. Anything in Vault with no matching entry is stale. This job is something you build and schedule; it is not a Vault feature." |
| 5.4 | "This month's activity export for the SPIFFE auth method." | The entities that logged in, with alias, first-use time and metadata. | "This is how you see which workloads authenticated, when, and through which mount. The export can lag up to 20 minutes, so the most recent logins may not show yet." |
| 5.5 | "Delete the stale entities." | `stale_entities_deleted: 5`, `per_pod_entities_remaining: 0`. | "Cleanup keeps identity manageable. Clients already recorded this month still count." |

### F. Just-in-time database credentials, no SPIRE: `demo-k8s-jit.sh`

7 pauses. Step 1.1 runs as soon as the script starts, so give checkpoint 1's opening line and the 1.1 tell before you launch it. Run `./scripts/demo-k8s-jit.sh reset` before you start; the lease from a previous run is already revoked.

**Checkpoint 1: Kubernetes auth login** (`kubernetes-login`)
Opening line: "Static database passwords are the credential most likely to leak. Here the workload never holds one for longer than a few minutes."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 1.1 *(config)* | "The Vault role for relationship-assistant." | Kubernetes auth role: service account `relationship-assistant` in namespace `assistants`, policies `identity-assistant-k8s-spiffe` and `identity-assistant-k8s-jit`. | "Bound to one service account in one namespace." |
| 1.2 | "The pod logs in with its service account token." | The login response: the two policies, a short-lived token (redacted), the service account metadata. | "No static secret. The workload's platform identity became a Vault token with exactly these policies." |

**Checkpoint 2: Just-in-time database credentials** (`broker-db-creds`)
Opening line: "With that token, the workload asks Vault for a database login."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 2.1 *(config)* | "The dynamic database role." | `assistant-insights-readonly`: the creation SQL, a 5-minute default TTL and a 30-minute maximum. | "Vault creates a Postgres user to this template on every request." |
| 2.2 | "Request the credentials." | A new `v-kubernet-assistan-...` user with a 5-minute lease. The password is redacted. | "This user did not exist a second ago and will be gone in five minutes." |

**Checkpoint 3: Relationship insights query** (`query-insights`)
Opening line: "Now the workload does real work with it."

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 3.1 | "Query the relationship data as that user." | Five `customer_relationships` rows, queried as the ephemeral user. | "The database's own logs name this exact user, so every query is attributable to the workload that asked for it." |

**Checkpoint 4: Lease revocation proof** (`revoke-lease`)
Opening line: "What if that credential leaks?"

| Step | Tell (before) | Show (on screen) | Tell (after) |
|---|---|---|---|
| 4.1 | "The lease behind the credential." | `vault lease lookup`: the expiry time. | "Vault tracks every credential it issued." |
| 4.2 | "Revoke it now, without waiting for the TTL." | `vault lease revoke`. | |
| 4.3 | "Try the same credential again." | The reconnect fails with `password authentication failed`. | "Revoked means gone: Vault dropped the user. A copied credential is now useless. That is the difference between a static secret and a just-in-time one." |

Background facts for Q&A:

- A Vault client is a unique entity per auth mount alias and namespace. Batch tokens count like service tokens. Clusters do not deduplicate with each other.
- Pre-created aliases are matched at login (verified on 2.2.2). Templated policies and group policies apply to batch tokens.
- `workload_id_patterns` supports a trailing `*` (prefix match) and `+` (one path segment).
- Vault Agent's SPIFFE auto-auth reads the SVID from a file (JWT) or uses a client certificate (X.509). It does not call the Workload API itself, which is why B pairs it with spiffe-helper.
- Vault does not attest workloads. In A, B and D SPIRE attests; in C, E and F Kubernetes auth is the trust source.

## Backup plan

- Each scenario has a VHS fallback recording in `media/` (see the table above). To re-record after changing a scenario, run `python3 demo/recordings/generate_tapes.py` (update its pause counts first if calls were added or removed), then `demo/recordings/record.sh [tape ...]` from the repository root. Each tape holds every pause for 8 seconds, so pause the video to talk longer.
- `./scripts/<scenario>.sh status` shows completed checkpoints. Any checkpoint can be replayed by name.
- If SPIRE misbehaves, `./scripts/bootstrap.sh spire-k8s` is safe to rerun. It restarts `fraud-reporter` and keeps entries and entities.
- If scenario D was interrupted, `./scripts/demo-identity-at-scale.sh reset` restores the baseline: ledger-sync at 1 replica, no per-pod entries or entities, fraud-scorer with one front door.
- If scenario F was run before, `./scripts/demo-k8s-jit.sh reset` lets it issue a fresh credential.
- For the performance replica and DR `iss` question, `./scripts/perf-repl-spiffe-issuer.sh` shows the replica minting with its own cluster address when `jwt_issuer_url` is not set.
