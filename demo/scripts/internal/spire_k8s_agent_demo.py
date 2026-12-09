"""Scenario B: no Vault or SPIFFE code in the application.

fraud-reporter runs three containers: spiffe-helper keeps a JWT-SVID on a
shared volume, Vault Agent logs in to Vault with it (SPIFFE auto-auth) and
renders dynamic Postgres credentials to a file, and the app only reads that
file. Short TTLs make the whole chain rotate during the demo.
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import time
from datetime import datetime, timezone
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
    print_info,
    print_json,
    print_reset,
    print_status,
    redact_secrets,
    run_captured,
    run_text_command,
    run_vault_command,
)
from hashibank_demo.vault_client import read_text

SCENARIO = "spire-k8s-agent"
PERSONA = "fraud-reporter"
SCRIPT_NAME = "demo-spire-k8s-agent.sh"
CHECKPOINT_FILE = scenario_state_path(SCENARIO)
DEMO_ROOT = Path("/workspace/demo")
ROOT_TOKEN_FILE = DEMO_ROOT / "runtime" / "hashibank-vault" / "root-token"

NAMESPACE = "fraud-ops"
POD = "fraud-reporter"
CONFIGMAP = "fraud-reporter-sidecars"
SPIFFE_ID = f"spiffe://spire.hashibank.demo/ns/{NAMESPACE}/sa/{POD}"
JWT_FILE = "/var/run/svid/jwt_svid.token"
SECRET_FILE = "/var/run/app-secrets/db.json"
VAULT_AUTH_PATH = "spire"
VAULT_ROLE = "fraud-reporter"
ROTATION_TIMEOUT_SECONDS = 150

VAULT_ENV = {
    "VAULT_ADDR": "https://hashibank-vault:8200",
    "VAULT_CACERT": "config/tls/hashibank-root-ca.crt",
}

STEPS = [
    DemoStep("sidecars", "Pod anatomy: helper, agent, app", "deployment-pattern"),
    DemoStep("jwt-svid", "JWT-SVID kept on a shared volume", "identity-artifact"),
    DemoStep("agent-login", "Vault Agent SPIFFE auto-auth", "vault-auth"),
    DemoStep("app-output", "The app reads a file", "business-proof"),
    DemoStep("rotation", "Everything rotates, the app does not notice", "operations"),
]


def _kubectl(args: str) -> str:
    return f"kubectl -n {NAMESPACE} {args}"


def _retry(read, attempts: int = 15):
    """The sidecars need a few seconds after a pod start to write their files."""
    for attempt in range(attempts):
        try:
            return read()
        except Exception:  # noqa: BLE001
            if attempt == attempts - 1:
                raise
            time.sleep(2)


def _read_jwt() -> str:
    return _retry(lambda: run_captured(_kubectl(f"exec {POD} -c vault-agent -- cat {JWT_FILE}")).strip())


def _claims(token: str) -> dict:
    payload = token.split(".")[1]
    payload += "=" * (-len(payload) % 4)
    return json.loads(base64.urlsafe_b64decode(payload))


def _utc(epoch: int) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).strftime("%H:%M:%S UTC")


def _claims_view(token: str) -> dict:
    claims = _claims(token)
    return {
        "sub": claims["sub"],
        "aud": claims["aud"],
        "issued_at": _utc(claims["iat"]),
        "expires_at": _utc(claims["exp"]),
        "lifetime_seconds": claims["exp"] - claims["iat"],
    }


def _secret_file() -> dict:
    return _retry(lambda: json.loads(run_captured(_kubectl(f"exec {POD} -c app -- cat {SECRET_FILE}"))))


def _db_user_from_logs(logs: str) -> str | None:
    users = re.findall(r"db_user=(\S+)", logs)
    return users[-1] if users else None


def _agent_events(since: str | None = None, last: int = 8) -> str:
    flag = f"--since-time={since}" if since else ""
    logs = run_captured(_kubectl(f"logs {POD} -c vault-agent {flag}"))
    keep = ("authenticating", "authentication successful", "re-authenticating", "rendered")
    lines = [line for line in logs.splitlines() if any(word in line for word in keep)][-last:]
    return "\n".join(lines) or "(no auth events yet)"


def sidecars_step(state: dict) -> dict:
    run_text_command(
        "fraud-reporter: three containers, one SPIFFE identity",
        _kubectl(
            f"get pod {POD} -o jsonpath='{{range .spec.containers[*]}}{{.name}}{{\"\\t\"}}{{.image}}{{\"\\n\"}}{{end}}'"
        ),
    )
    run_text_command(
        "spiffe-helper: fetch a JWT-SVID for audience vault-spire-demo and keep it fresh",
        _kubectl(f"get configmap {CONFIGMAP} -o jsonpath='{{.data.helper\\.conf}}'"),
    )
    run_text_command(
        "Vault Agent: SPIFFE auto-auth, then a template renders DB credentials",
        _kubectl(f"get configmap {CONFIGMAP} -o jsonpath='{{.data.agent\\.hcl}}' | sed -n '/^auto_auth/,$p'"),
    )
    app_py = run_captured(_kubectl(f"get configmap {CONFIGMAP} -o jsonpath='{{.data.app\\.py}}'"))
    imports = [line for line in app_py.splitlines() if line.startswith(("import", "from"))]
    print_json(
        "The application's imports: no Vault SDK, no SPIFFE library",
        {"imports": imports, "reads": SECRET_FILE},
    )
    summary = {"containers": ["spiffe-helper", "vault-agent", "app"], "app_imports": imports}
    record_step(state, STEPS, "sidecars", summary=summary)
    return summary


def jwt_svid_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "jwt-svid")
    run_text_command(
        "spiffe-helper log: JWT-SVID refreshed at half its lifetime",
        _kubectl(f"logs {POD} -c spiffe-helper --tail=4"),
    )
    token = _read_jwt()
    view = _claims_view(token)
    print_json(
        f"Claims of {JWT_FILE} (shared with the Vault Agent container)",
        view,
        command=f"kubectl -n {NAMESPACE} exec {POD} -c vault-agent -- cat {JWT_FILE} | cut -d. -f2 | base64 -d",
    )
    # The same JWT-SVID logs in to Vault directly; Vault Agent only automates this call.
    login = json.loads(
        run_captured(
            f"curl --silent --show-error --cacert $VAULT_CACERT --request POST "
            f"--header 'Authorization: Bearer {token}' "
            f"--data '{{\"role\": \"{VAULT_ROLE}\", \"type\": \"jwt\"}}' "
            f"$VAULT_ADDR/v1/auth/{VAULT_AUTH_PATH}/login",
            env=VAULT_ENV,
        )
    )
    if login.get("errors"):
        raise RuntimeError(f"JWT-SVID login failed: {login['errors']}")
    auth = login["auth"]
    print_json(
        "The same JWT-SVID logs in to Vault directly, no Agent involved",
        redact_secrets(
            {
                "client_token": auth["client_token"],
                "accessor": auth["accessor"],
                "token_type": auth["token_type"],
                "lease_duration": auth["lease_duration"],
                "policies": auth["policies"],
                "spiffe_id": auth["metadata"].get("spiffe_id"),
                "entity_id": auth["entity_id"],
            }
        ),
        command=(
            "curl -H 'Authorization: Bearer <JWT-SVID>' "
            f"-d '{{\"role\": \"{VAULT_ROLE}\", \"type\": \"jwt\"}}' "
            f"$VAULT_ADDR/v1/auth/{VAULT_AUTH_PATH}/login"
        ),
    )
    summary = {**view, "direct_login_entity_id": auth["entity_id"]}
    record_step(state, STEPS, "jwt-svid", summary=summary, artifacts={"iat": _claims(token)["iat"]})
    return summary


def agent_login_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "agent-login")
    root_token = read_text(ROOT_TOKEN_FILE)

    run_vault_command(
        "Vault role for the sidecar: one SPIFFE ID, 60s service token",
        f"vault read auth/{VAULT_AUTH_PATH}/role/{VAULT_ROLE}",
        token=root_token,
    )
    events = _agent_events()
    print_json(
        "Vault Agent log: authenticated with the JWT-SVID and rendered the template",
        events.splitlines(),
        command=f"kubectl -n {NAMESPACE} logs {POD} -c vault-agent | grep -E 'authenticat|rendered' | tail -8",
    )

    accessor = json.loads(
        run_captured("vault auth list -format=json", env={**VAULT_ENV, "VAULT_TOKEN": root_token})
    )[f"{VAULT_AUTH_PATH}/"]["accessor"]
    entity = json.loads(
        run_captured(
            f"vault write -format=json identity/lookup/entity alias_name={SPIFFE_ID} alias_mount_accessor={accessor}",
            env={**VAULT_ENV, "VAULT_TOKEN": root_token},
        )
    )["data"]
    print_json(
        "One entity for the workload, however often the agent logs in",
        {"entity_name": entity["name"], "aliases": [alias["name"] for alias in entity["aliases"]]},
        command=f"vault write identity/lookup/entity alias_name={SPIFFE_ID} alias_mount_accessor=<auth/{VAULT_AUTH_PATH} accessor>",
    )

    secret = _secret_file()
    print_json(
        f"Rendered {SECRET_FILE} (password redacted here)",
        {**secret, "password": "(redacted)"},
        command=f"kubectl -n {NAMESPACE} exec {POD} -c app -- cat {SECRET_FILE}",
    )
    summary = {"entity_name": entity["name"], "db_username": secret["username"]}
    record_step(state, STEPS, "agent-login", summary=summary, artifacts={"db_username": secret["username"]})
    return summary


def app_output_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "app-output")
    logs = run_text_command(
        "The app: read the file, connect, query (every 10s)",
        _kubectl(f"logs {POD} -c app --tail=6"),
    )
    summary = {"db_user": _db_user_from_logs(logs)}
    record_step(state, STEPS, "app-output", summary=summary)
    return summary


def rotation_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "rotation")
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    first_iat = _claims(_read_jwt())["iat"]
    first_user = _secret_file()["username"]

    print_info(
        "Waiting for the next rotation: JWT-SVID (60s), Vault token (60s), DB credentials (lease follows the token)...",
    )
    deadline = time.monotonic() + ROTATION_TIMEOUT_SECONDS
    new_iat, new_user = first_iat, first_user
    while time.monotonic() < deadline:
        new_iat = _claims(_read_jwt())["iat"]
        new_user = _secret_file()["username"]
        app_logs = run_captured(_kubectl(f"logs {POD} -c app --since-time={started}"))
        if new_iat != first_iat and new_user != first_user and f"db_user={new_user}" in app_logs:
            break
        time.sleep(5)
    else:
        raise RuntimeError("No full rotation observed within the timeout")

    print_json(
        "New JWT-SVID from spiffe-helper",
        _claims_view(_read_jwt()),
        command=f"kubectl -n {NAMESPACE} exec {POD} -c vault-agent -- cat {JWT_FILE} | cut -d. -f2 | base64 -d",
    )
    print_json(
        "Vault Agent re-authenticated with it and re-rendered the template",
        _agent_events(started).splitlines(),
        command=f"kubectl -n {NAMESPACE} logs {POD} -c vault-agent --since-time={started} | grep -E 'authenticat|rendered'",
    )
    run_text_command(
        "The app switched to the new database user without a restart or a code change",
        _kubectl(f"logs {POD} -c app --since-time={started}"),
    )
    summary = {
        "jwt_rotated": new_iat != first_iat,
        "db_user_before": first_user,
        "db_user_after": new_user,
        "pod_restarts": int(
            run_captured(_kubectl(f"get pod {POD} -o jsonpath='{{.status.containerStatuses[?(@.name==\"app\")].restartCount}}'"))
            or 0
        ),
    }
    print_json("Rotation result", summary)
    record_step(state, STEPS, "rotation", summary=summary, prepared_payload=summary)
    return summary


STEP_HANDLERS = {
    "sidecars": sidecars_step,
    "jwt-svid": jwt_svid_step,
    "agent-login": agent_login_step,
    "app-output": app_output_step,
    "rotation": rotation_step,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Vault Agent SPIFFE auto-auth with a SPIRE JWT-SVID.")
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
                set_checkpoint(STEPS, step.id)
                STEP_HANDLERS[step.id](state)
                save_state(SCENARIO, state)
            return

        state = load_state(SCENARIO, PERSONA, STEPS)
        set_checkpoint(STEPS, args.command)
        STEP_HANDLERS[args.command](state)
        save_state(SCENARIO, state)
    except Exception as exc:  # noqa: BLE001
        print(json.dumps({"scenario": SCENARIO, "command": args.command, "error": str(exc)}, indent=2), file=sys.stderr)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
