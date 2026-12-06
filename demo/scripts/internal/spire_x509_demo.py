from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

from hashibank_demo.checkpoints import (
    DemoStep,
    load_state,
    record_step,
    require_step_dependencies,
    reset_state,
    save_state,
)
from hashibank_demo.transcript import (
    print_highlights,
    print_info,
    print_reset,
    print_status,
    print_step_footer,
    run_text_command,
    run_vault_command,
)
from hashibank_demo.vault_client import (
    read_text,
    read_vault_path,
)

SCENARIO = "spire-x509"
PERSONA = "vault-spire-x509-client"
SCRIPT_NAME = "demo-spire-x509.sh"
PAGE_URL = os.environ.get("FRAUD_WEB_URL", "http://localhost:18081/")

DEMO_ROOT = Path("/workspace/demo")
RUNTIME_DIR = DEMO_ROOT / "runtime"
EVIDENCE_DIR = RUNTIME_DIR / "evidence" / "x509-svid-test"
TLS_DIR = DEMO_ROOT / "config" / "tls"
VAULT_ADDR = "https://hashibank-vault:8200"
CA_CERT = TLS_DIR / "hashibank-root-ca.crt"
ROOT_TOKEN_FILE = RUNTIME_DIR / "hashibank-vault" / "root-token"
SPIRE_AGENT_SOCKET_PATH = "/run/spire/agent/public/api.sock"
SPIFFE_X509_AUTH_PATH = "spiffe-x509"
SPIFFE_X509_ROLE = "vault-spire-x509-client"
SPIRE_WORKLOAD_ID = "spiffe://spire.hashibank.demo/workloads/vault-spire-client"
DB_CREDS_PATH = "database/creds/fraud-readonly"
POSTGRES_HOST = "postgres-hashibank"
POSTGRES_PORT = 5432
POSTGRES_DB = "hashibank"

STEPS = [
    DemoStep("fetch-x509", "X.509-SVID fetch", "identity-artifact"),
    DemoStep("spiffe-x509-auth", "SPIFFE X.509 auth", "trust-decision"),
    DemoStep("db-creds", "DB creds fetch", "business-proof"),
    DemoStep("final-reveal", "Fraud data reveal", "final-reveal-prep"),
]


def save_evidence_file(subdir: str, filename: str, content: str) -> None:
    """Save evidence to a file in the evidence directory."""
    evidence_path = EVIDENCE_DIR / subdir / filename
    evidence_path.parent.mkdir(parents=True, exist_ok=True)
    evidence_path.write_text(content)


def run_command_with_evidence(description: str, command: str, evidence_file: str, **kwargs) -> str:
    """Run a command, capture output, and save as evidence."""
    print(f"\n=== {description} ===")
    print(f"Command: {command}\n")
    
    # Save command to evidence
    save_evidence_file("commands", evidence_file + ".sh", command)
    
    # Run command
    result = subprocess.run(
        command,
        shell=True,
        capture_output=True,
        text=True,
        **kwargs
    )
    
    output = result.stdout if result.returncode == 0 else result.stderr
    print(output)
    
    # Save output to evidence
    save_evidence_file("responses", evidence_file + ".txt", output)
    
    if result.returncode != 0:
        save_evidence_file("responses", evidence_file + ".error.txt", 
                          f"Exit code: {result.returncode}\n{result.stderr}")
        raise RuntimeError(f"Command failed with exit code {result.returncode}: {command}")
    
    return output


def identity_artifact_step(state: dict) -> dict:
    """Fetch X.509-SVID from SPIRE agent."""
    print("\n" + "="*80)
    print("STEP 1: Fetching X.509-SVID from SPIRE Agent")
    print("="*80)
    
    # Use SPIRE's native certificate output format
    cert_dir = EVIDENCE_DIR / "certificates"
    cert_dir.mkdir(parents=True, exist_ok=True)
    
    fetch_output = run_command_with_evidence(
        "SPIRE X.509-SVID fetch with native PEM output",
        f"spire-agent api fetch x509 -socketPath {SPIRE_AGENT_SOCKET_PATH} -write {cert_dir}",
        "01-fetch-x509-svid"
    )
    
    # Parse SPIRE output to extract SPIFFE ID
    spiffe_id = ""
    for line in fetch_output.split('\n'):
        if line.startswith('SPIFFE ID:'):
            spiffe_id = line.split(':', 1)[1].strip()
            break
    
    if not spiffe_id:
        raise RuntimeError("Failed to extract SPIFFE ID from SPIRE output")
    
    # SPIRE writes files as svid.0.pem, svid.0.key, bundle.0.pem
    svid_file = cert_dir / "svid.0.pem"
    key_file = cert_dir / "svid.0.key"
    bundle_file = cert_dir / "bundle.0.pem"
    
    if not svid_file.exists() or not key_file.exists():
        raise RuntimeError(f"SPIRE did not create expected certificate files in {cert_dir}")
    
    # Inspect certificate
    cert_inspect = run_command_with_evidence(
        "X.509-SVID certificate inspection",
        f"openssl x509 -in {svid_file} -text -noout",
        "02-inspect-certificate"
    )
    
    print_highlights(
        f"SPIFFE ID = {spiffe_id}",
        f"Certificate: {svid_file}",
        f"Private Key: {key_file}",
        f"Bundle: {bundle_file}",
        "X.509-SVID successfully fetched from SPIRE agent"
    )
    
    summary = {
        "spiffe_id": spiffe_id,
        "cert_file": str(svid_file),
        "key_file": str(key_file),
        "bundle_file": str(bundle_file),
    }
    
    record_step(
        state,
        STEPS,
        "fetch-x509",
        summary=summary,
        artifacts={
            "spiffe_id": spiffe_id,
            "cert_file": str(svid_file),
            "key_file": str(key_file),
            "bundle_file": str(bundle_file),
        },
    )
    
    return summary


def trust_decision_step(state: dict) -> dict:
    """Authenticate to Vault using X.509-SVID."""
    print("\n" + "="*80)
    print("STEP 2: Authenticating to Vault with X.509-SVID")
    print("="*80)
    
    require_step_dependencies(state, STEPS, "spiffe-x509-auth")
    x509_artifacts = state["steps"]["fetch-x509"]["artifacts"]
    
    root_token = read_text(ROOT_TOKEN_FILE)
    
    # Show Vault SPIFFE X.509 auth configuration
    run_vault_command(
        "Vault SPIFFE X.509 auth configuration",
        f"vault read auth/{SPIFFE_X509_AUTH_PATH}/config",
        token=root_token,
    )
    
    run_vault_command(
        "Vault SPIFFE X.509 auth role",
        f"vault read auth/{SPIFFE_X509_AUTH_PATH}/role/{SPIFFE_X509_ROLE}",
        token=root_token,
    )
    
    # Use SPIRE-generated certificate files
    cert_file = Path(x509_artifacts["cert_file"])
    key_file = Path(x509_artifacts["key_file"])
    
    # Attempt authentication using X.509-SVID
    auth_command = f"""curl -s --cacert {CA_CERT} \\
  --cert {cert_file} \\
  --key {key_file} \\
  -X POST \\
  -d '{{"role": "{SPIFFE_X509_ROLE}"}}' \\
  {VAULT_ADDR}/v1/auth/{SPIFFE_X509_AUTH_PATH}/login"""
    
    print(f"\n=== Vault SPIFFE X.509 login ===")
    print(f"Command: {auth_command}\n")
    
    save_evidence_file("commands", "03-x509-login.sh", auth_command)
    
    try:
        result = subprocess.run(
            auth_command,
            shell=True,
            capture_output=True,
            text=True,
        )
        
        auth_response = result.stdout
        save_evidence_file("responses", "03-x509-login.json", auth_response)
        
        print(auth_response)
        
        if result.returncode != 0:
            error_msg = f"Authentication failed with exit code {result.returncode}"
            save_evidence_file("responses", "03-x509-login.error.txt", 
                             f"{error_msg}\n{result.stderr}")
            raise RuntimeError(error_msg)
        
        # Parse response
        auth_data = json.loads(auth_response)
        
        if "errors" in auth_data:
            error_msg = f"Vault returned errors: {auth_data['errors']}"
            save_evidence_file("responses", "03-x509-login.error.txt", error_msg)
            raise RuntimeError(error_msg)
        
        if "auth" not in auth_data:
            error_msg = "No auth data in response"
            save_evidence_file("responses", "03-x509-login.error.txt", 
                             f"{error_msg}\nResponse: {auth_response}")
            raise RuntimeError(error_msg)
        
        auth_info = auth_data["auth"]
        client_token = auth_info.get("client_token")
        policies = auth_info.get("policies", [])
        metadata = auth_info.get("metadata", {})
        
        print_highlights(
            "✓ X.509-SVID authentication SUCCESSFUL!",
            f"Policies = {', '.join(policies)}",
            f"Metadata = {json.dumps(metadata, indent=2)}",
            "This proves the fix works: Vault accepted X.509-SVID with bundle trust!"
        )
        
        summary = {
            "authentication_successful": True,
            "vault_policies": policies,
            "vault_metadata": metadata,
        }
        
        record_step(
            state,
            STEPS,
            "spiffe-x509-auth",
            summary=summary,
            artifacts={
                "client_token": client_token,
                "vault_policies": policies,
                "vault_metadata": metadata,
            },
        )
        
        return summary
        
    except json.JSONDecodeError as e:
        error_msg = f"Failed to parse authentication response: {e}"
        save_evidence_file("responses", "03-x509-login.error.txt", error_msg)
        raise RuntimeError(error_msg)


def db_creds_step(state: dict) -> dict:
    """Fetch database credentials using Vault token."""
    print("\n" + "="*80)
    print("STEP 3: Fetching Database Credentials")
    print("="*80)
    
    require_step_dependencies(state, STEPS, "db-creds")
    root_token = read_text(ROOT_TOKEN_FILE)
    access_token = state["steps"]["spiffe-x509-auth"]["artifacts"]["client_token"]
    
    run_vault_command(
        "Fraud readonly database role",
        "vault read database/roles/fraud-readonly",
        token=root_token,
    )
    
    run_vault_command(
        "Dynamic Postgres credentials from Vault",
        f"vault read {DB_CREDS_PATH}",
        token=access_token,
    )
    
    response = read_vault_path(VAULT_ADDR, str(CA_CERT), access_token, DB_CREDS_PATH)
    
    summary = {
        "db_username": response["data"]["username"],
        "db_lease_id": response.get("lease_id"),
        "db_lease_duration": response.get("lease_duration"),
    }
    
    # Save credentials evidence
    save_evidence_file("responses", "04-db-credentials.json", json.dumps(response, indent=2))
    
    print_highlights(
        f"db_username = {summary['db_username']}",
        f"lease_id = {summary['db_lease_id']}",
        f"lease_duration = {summary['db_lease_duration']} seconds",
    )
    
    record_step(
        state,
        STEPS,
        "db-creds",
        summary=summary,
        artifacts={
            "db_username": summary["db_username"],
            "db_password": response["data"]["password"],
            "db_lease_id": summary["db_lease_id"],
            "db_lease_duration": summary["db_lease_duration"],
        },
    )
    
    return summary


def final_reveal_step(state: dict) -> dict:
    """Query database and display results."""
    print("\n" + "="*80)
    print("STEP 4: Querying Database with Dynamic Credentials")
    print("="*80)
    
    require_step_dependencies(state, STEPS, "final-reveal")
    x509_artifacts = state["steps"]["fetch-x509"]["artifacts"]
    auth_artifacts = state["steps"]["spiffe-x509-auth"]["artifacts"]
    db_artifacts = state["steps"]["db-creds"]["artifacts"]
    
    rows_output = run_text_command(
        "Fraud alerts query with Vault-issued Postgres credentials",
        f"""
        python - <<'PY'
import json
import os
from psycopg import connect
from psycopg.rows import dict_row

with connect(
    host={json.dumps(POSTGRES_HOST)},
    port={POSTGRES_PORT},
    dbname={json.dumps(POSTGRES_DB)},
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
        rows = []
        for row in cur.fetchall():
            item = dict(row)
            item["amount"] = float(item["amount"])
            item["event_time"] = item["event_time"].isoformat()
            rows.append(item)
        print(json.dumps(rows, indent=2))
PY
        """,
        env={
            "DB_USERNAME": db_artifacts["db_username"],
            "DB_PASSWORD": db_artifacts["db_password"],
        },
        show_command=False,
    )
    
    rows = json.loads(rows_output)
    
    # Save query results
    save_evidence_file("responses", "05-fraud-query-results.json", json.dumps(rows, indent=2))
    
    # Create final evidence summary
    evidence_summary = {
        "test_timestamp": datetime.now(timezone.utc).isoformat(),
        "vault_version": os.environ.get("VAULT_ENTERPRISE_IMAGE", "hashicorp/vault-enterprise:2.2.2-ent").split(":")[-1],
        "spiffe_id": x509_artifacts["spiffe_id"],
        "authentication_method": "X.509-SVID with bundle trust",
        "authentication_successful": True,
        "vault_policies": auth_artifacts["vault_policies"],
        "db_username": db_artifacts["db_username"],
        "query_rows_returned": len(rows),
        "evidence_location": str(EVIDENCE_DIR),
    }
    
    save_evidence_file("", "test-summary.json", json.dumps(evidence_summary, indent=2))
    
    print_highlights(
        f"✓ Successfully queried {len(rows)} fraud alert rows",
        f"✓ X.509-SVID authentication with bundle trust: WORKING",
        f"✓ End-to-end flow validated",
        f"Evidence saved to: {EVIDENCE_DIR}",
    )
    
    print_info(f"\nFraud dashboard URL: {PAGE_URL}")
    
    summary = {
        "test_successful": True,
        "query_rows": len(rows),
        "evidence_dir": str(EVIDENCE_DIR),
    }
    
    record_step(
        state,
        STEPS,
        "final-reveal",
        summary=summary,
        prepared_payload=evidence_summary,
    )
    
    return summary


def execute_step(state: dict, step_id: str) -> dict:
    if step_id == "fetch-x509":
        return identity_artifact_step(state)
    if step_id == "spiffe-x509-auth":
        return trust_decision_step(state)
    if step_id == "db-creds":
        return db_creds_step(state)
    if step_id == "final-reveal":
        return final_reveal_step(state)
    raise RuntimeError(f"Unsupported SPIRE X.509 checkpoint: {step_id}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run interactive SPIRE X.509-SVID authentication test.")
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
            print_reset(SCENARIO, "runtime/checkpoints/spire-x509.json", 
                       extra_lines=[f"Evidence directory: {EVIDENCE_DIR}"])
            return
        
        if args.command == "status":
            state = load_state(SCENARIO, PERSONA, STEPS)
            print_status(state, SCRIPT_NAME, 
                        extra_lines=[f"Evidence directory: {EVIDENCE_DIR}"])
            return
        
        if args.command == "all":
            reset_state(SCENARIO)
            state = load_state(SCENARIO, PERSONA, STEPS)
            for step in STEPS:
                execute_step(state, step.id)
                save_state(SCENARIO, state)
                print_step_footer(state, SCRIPT_NAME, 
                                 extra_lines=[f"Evidence: {EVIDENCE_DIR}"] if step.id == "final-reveal" else None)
            return
        
        state = load_state(SCENARIO, PERSONA, STEPS)
        execute_step(state, args.command)
        save_state(SCENARIO, state)
        print_step_footer(state, SCRIPT_NAME, 
                         extra_lines=[f"Evidence: {EVIDENCE_DIR}"] if args.command == "final-reveal" else None)
    except Exception as exc:
        print(json.dumps({"scenario": SCENARIO, "command": args.command, "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
