"""Scenario A: SPIRE in Kubernetes, from attestation to database access.

fraud-scorer (namespace fraud-ops) receives an X.509-SVID from the SPIRE
agent on its node, proves that identity to Vault over mTLS, and uses the
resulting Vault token to get a short-lived Postgres login.
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
from pathlib import Path

from hashibank_demo.checkpoints import (
    DemoStep,
    load_state,
    record_step,
    require_step_dependencies,
    reset_state,
    save_state,
    scenario_state_path,
    step_artifacts,
)
from hashibank_demo.transcript import (
    set_checkpoint,
    print_json,
    print_reset,
    print_status,
    run_captured,
    run_text_command,
    run_vault_command,
)
from hashibank_demo.vault_client import read_text

SCENARIO = "spire-k8s-x509"
PERSONA = "fraud-scorer"
SCRIPT_NAME = "demo-spire-k8s-x509.sh"
CHECKPOINT_FILE = scenario_state_path(SCENARIO)
DEMO_ROOT = Path("/workspace/demo")
ROOT_TOKEN_FILE = DEMO_ROOT / "runtime" / "hashibank-vault" / "root-token"

TRUST_DOMAIN = "spire.hashibank.demo"
WORKLOAD_NAMESPACE = "fraud-ops"
POD_NAME = "fraud-scorer"
SPIFFE_ID = f"spiffe://{TRUST_DOMAIN}/ns/{WORKLOAD_NAMESPACE}/sa/{POD_NAME}"
SPIRE_NAMESPACE = "spire-system"
SPIRE_SERVER_POD = "spire-server-0"
SPIRE_SERVER_SOCKET = "/run/spire/server/private/api.sock"
AGENT_SOCKET = "/run/spire/sockets/agent.sock"
SVID_DIR = "/tmp/spire-svid"
VAULT_AUTH_PATH = "spire"
VAULT_ROLE = "fraud-ops"
DB_ROLE = "fraud-readonly"
POSTGRES_HOST = "host.docker.internal"
POSTGRES_PORT = 15432
POSTGRES_DB = "hashibank"

STEPS = [
    DemoStep("attestation", "Node and workload attestation", "identity-issuer"),
    DemoStep("fetch-svid", "X.509-SVID from the Workload API", "identity-artifact"),
    DemoStep("verify-chain", "Trust chain to the Vault root", "identity-artifact"),
    DemoStep("vault-login", "Vault login with the X.509-SVID", "vault-auth"),
    DemoStep("database-access", "Dynamic Postgres credentials", "business-proof"),
]


def _spire_server(args: str) -> str:
    return (
        f"kubectl exec -n {SPIRE_NAMESPACE} {SPIRE_SERVER_POD} -c spire-server -- "
        f"/opt/spire/bin/spire-server {args} -socketPath {SPIRE_SERVER_SOCKET}"
    )


def _pod(script: str) -> str:
    """kubectl exec into fraud-scorer; the script runs in the workload container."""
    return f"kubectl exec -n {WORKLOAD_NAMESPACE} {POD_NAME} -c workload -- bash -lc {shlex.quote(script)}"


def _vault_login_script() -> str:
    return (
        f"curl --silent --show-error --cacert $VAULT_CACERT "
        f"--cert {SVID_DIR}/svid.0.pem --key {SVID_DIR}/svid.0.key "
        f"--request POST --data '{{\"role\": \"{VAULT_ROLE}\"}}' "
        f"$VAULT_ADDR/v1/auth/{VAULT_AUTH_PATH}/login"
    )


def attestation_step(state: dict) -> dict:
    set_checkpoint(STEPS, "attestation")
    run_text_command(
        "Agents SPIRE has attested (node attestation with k8s_psat)",
        _spire_server("agent list"),
    )
    run_text_command(
        f"Registration entry for {POD_NAME}",
        _spire_server(f"entry show -spiffeID {SPIFFE_ID}"),
    )
    pod_facts = run_text_command(
        f"What Kubernetes reports about the {POD_NAME} pod",
        f"kubectl get pod -n {WORKLOAD_NAMESPACE} {POD_NAME} "
        "-o jsonpath='namespace={.metadata.namespace}{\"\\n\"}serviceAccount={.spec.serviceAccountName}{\"\\n\"}node={.spec.nodeName}{\"\\n\"}'",
    )
    summary = {
        "spiffe_id": SPIFFE_ID,
        "selectors": [f"k8s:ns:{WORKLOAD_NAMESPACE}", f"k8s:sa:{POD_NAME}"],
        "pod_facts": pod_facts.splitlines(),
    }
    record_step(state, STEPS, "attestation", summary=summary)
    return summary


def fetch_svid_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "fetch-svid")
    set_checkpoint(STEPS, "fetch-svid")
    run_text_command(
        f"{POD_NAME} fetches its X.509-SVID from the Workload API",
        _pod(
            f"rm -rf {SVID_DIR} && mkdir -p {SVID_DIR} && "
            f"spire-agent api fetch x509 -socketPath {AGENT_SOCKET} -write {SVID_DIR}"
        ),
    )
    run_text_command(
        "Inside the X.509-SVID",
        _pod(
            f"openssl x509 -in {SVID_DIR}/svid.0.pem -noout -subject -issuer "
            "-ext subjectAltName -startdate -enddate"
        ),
    )
    summary = {"spiffe_id": SPIFFE_ID, "svid_dir": SVID_DIR}
    record_step(state, STEPS, "fetch-svid", summary=summary, artifacts=summary)
    return summary


def verify_chain_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "verify-chain")
    root_token = read_text(ROOT_TOKEN_FILE)
    set_checkpoint(STEPS, "verify-chain")

    run_text_command(
        "Certificates in the SVID",
        _pod(f"openssl crl2pkcs7 -nocrl -certfile {SVID_DIR}/svid.0.pem | openssl pkcs7 -print_certs -noout"),
    )
    run_text_command(
        "Verify the SVID against SPIRE's trust bundle",
        _pod(f"openssl verify -CAfile {SVID_DIR}/bundle.0.pem -untrusted {SVID_DIR}/svid.0.pem {SVID_DIR}/svid.0.pem"),
    )
    bundle_root = run_text_command(
        "Root of SPIRE's trust bundle",
        _pod(f"openssl x509 -in {SVID_DIR}/bundle.0.pem -noout -subject -fingerprint -sha256"),
    )
    vault_root = run_vault_command(
        "Root held by Vault PKI (spire-pki)",
        "vault read -field=certificate spire-pki/cert/ca | openssl x509 -noout -subject -fingerprint -sha256",
        token=root_token,
    )

    def _fingerprint(text: str) -> str:
        for line in text.splitlines():
            if "Fingerprint=" in line:
                return line.split("=", 1)[1].strip()
        return ""

    match = bool(_fingerprint(bundle_root)) and _fingerprint(bundle_root) == _fingerprint(vault_root)
    if not match:
        raise RuntimeError("SPIRE trust bundle root does not match the Vault spire-pki root")
    summary = {"chain_verified": True, "root_matches_vault_spire_pki": match}
    print_json(
        "Check: SPIRE's bundle root matches Vault's root",
        summary,
    )
    record_step(state, STEPS, "verify-chain", summary=summary)
    return summary


def vault_login_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "vault-login")
    root_token = read_text(ROOT_TOKEN_FILE)
    set_checkpoint(STEPS, "vault-login")

    auth_config = json.loads(
        run_captured(
            f"vault read -format=json auth/{VAULT_AUTH_PATH}/config",
            env={
                "VAULT_ADDR": "https://hashibank-vault:8200",
                "VAULT_CACERT": "config/tls/hashibank-root-ca.crt",
                "VAULT_TOKEN": root_token,
            },
        )
    )["data"]
    print_json(
        "How Vault trusts SPIRE: the SPIFFE auth method's configuration",
        {
            key: auth_config.get(key)
            for key in (
                "trust_domain",
                "profile",
                "endpoint_url",
                "audience",
                "cached_bundle_fetched_at",
                "cached_bundle_refresh_hint",
            )
        },
        command=f"vault read auth/{VAULT_AUTH_PATH}/config",
    )
    run_vault_command(
        "Vault role: which SPIFFE IDs may log in, and what they get",
        f"vault read auth/{VAULT_AUTH_PATH}/role/{VAULT_ROLE}",
        token=root_token,
    )

    login = json.loads(run_captured(_pod(_vault_login_script())))
    if login.get("errors"):
        raise RuntimeError(f"Vault login failed: {login['errors']}")
    auth = login["auth"]
    print_json(
        f"{POD_NAME} logs in with its X.509-SVID over mutual TLS",
        {
            "token_type": auth["token_type"],
            "policies": auth["policies"],
            "lease_duration": auth["lease_duration"],
            "entity_id": auth["entity_id"],
            "metadata": auth["metadata"],
        },
        command=f"curl --cert {SVID_DIR}/svid.0.pem --key {SVID_DIR}/svid.0.key \\\n"
        f"  --data '{{\"role\": \"{VAULT_ROLE}\"}}' $VAULT_ADDR/v1/auth/{VAULT_AUTH_PATH}/login",
    )

    entity = json.loads(
        run_captured(
            f"vault read -format=json identity/entity/id/{auth['entity_id']}",
            env={
                "VAULT_ADDR": "https://hashibank-vault:8200",
                "VAULT_CACERT": "config/tls/hashibank-root-ca.crt",
                "VAULT_TOKEN": root_token,
            },
        )
    )["data"]
    print_json(
        "The Vault entity behind that token",
        {
            "entity_name": entity["name"],
            "aliases": [
                {"name": alias["name"], "mount_path": alias["mount_path"], "mount_type": alias["mount_type"]}
                for alias in entity["aliases"]
            ],
        },
        command=f"vault read identity/entity/id/{auth['entity_id']}",
    )

    summary = {
        "spiffe_id": auth["metadata"]["spiffe_id"],
        "entity_id": auth["entity_id"],
        "policies": auth["policies"],
    }
    record_step(
        state,
        STEPS,
        "vault-login",
        summary=summary,
        artifacts={"client_token": auth["client_token"]},
    )
    return summary


def database_access_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "database-access")
    token = step_artifacts(state, "vault-login")["client_token"]
    set_checkpoint(STEPS, "database-access")

    creds = json.loads(
        run_captured(
            _pod(
                f"curl --silent --show-error --cacert $VAULT_CACERT --header 'X-Vault-Token: {token}' "
                f"$VAULT_ADDR/v1/database/creds/{DB_ROLE}"
            )
        )
    )
    if creds.get("errors"):
        raise RuntimeError(f"Credential request failed: {creds['errors']}")
    username = creds["data"]["username"]
    password = creds["data"]["password"]
    print_json(
        f"Vault creates a Postgres login for {POD_NAME}",
        {
            "lease_id": creds["lease_id"],
            "lease_duration": creds["lease_duration"],
            "username": username,
            "password": "(redacted)",
        },
        command=f"vault read database/creds/{DB_ROLE}",
    )

    query = f"""python3 - <<'PY'
import json
from psycopg import connect
from psycopg.rows import dict_row

with connect(host="{POSTGRES_HOST}", port={POSTGRES_PORT}, dbname="{POSTGRES_DB}",
             user={json.dumps(username)}, password={json.dumps(password)}, row_factory=dict_row) as conn:
    rows = conn.execute(
        "SELECT account_mask, severity, status, amount, merchant FROM fraud_alerts ORDER BY event_time DESC LIMIT 5"
    ).fetchall()
print(json.dumps(rows, default=str))
PY"""
    rows = json.loads(run_captured(_pod(query)))
    print_json(
        f"{POD_NAME} queries fraud_alerts with that login",
        rows,
        command=f"psql 'host={POSTGRES_HOST} port={POSTGRES_PORT} dbname={POSTGRES_DB} user={username}' "
        "-c 'SELECT ... FROM fraud_alerts'",
    )

    summary = {
        "db_username": username,
        "lease_duration": creds["lease_duration"],
        "rows_returned": len(rows),
    }
    record_step(state, STEPS, "database-access", summary=summary, prepared_payload={"rows": rows})
    return summary


STEP_HANDLERS = {
    "attestation": attestation_step,
    "fetch-svid": fetch_svid_step,
    "verify-chain": verify_chain_step,
    "vault-login": vault_login_step,
    "database-access": database_access_step,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="SPIRE in Kubernetes: attestation to database access.")
    parser.add_argument(
        "command",
        nargs="?",
        default="all",
        choices=[step.id for step in STEPS] + ["all", "status", "reset"],
    )
    args = parser.parse_args()

    try:
        if args.command == "reset":
            reset_state(SCENARIO)
            print_reset(SCENARIO, str(CHECKPOINT_FILE))
            return

        if args.command == "status":
            print_status(load_state(SCENARIO, PERSONA, STEPS), SCRIPT_NAME)
            return

        if args.command == "all":
            reset_state(SCENARIO)
            state = load_state(SCENARIO, PERSONA, STEPS)
            for step in STEPS:
                STEP_HANDLERS[step.id](state)
                save_state(SCENARIO, state)
            return

        state = load_state(SCENARIO, PERSONA, STEPS)
        STEP_HANDLERS[args.command](state)
        save_state(SCENARIO, state)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"scenario": SCENARIO, "command": args.command, "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
