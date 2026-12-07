"""Scenario D: managing identities and entities at scale.

Five checkpoints, each answering a question architects ask once workload
identity grows past a handful of services:

1. x509-patterns   Which X.509 pattern creates Vault entities?
2. id-design       How does SPIFFE ID design set entity cardinality?
3. front-doors     What happens when one workload uses two auth methods?
4. policy-at-scale How do you avoid a role and a policy per workload?
5. lifecycle       Entities do not expire: how do you keep them clean?
"""
from __future__ import annotations

import argparse
import json
import shlex
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

from hashibank_demo.checkpoints import (
    DemoStep,
    load_state,
    record_step,
    require_step_dependencies,
    reset_state,
    save_state,
    scenario_state_path,
)
from hashibank_demo.transcript import (
    print_info,
    print_json,
    print_reset,
    print_status,
    run_captured,
    run_text_command,
)
from hashibank_demo.vault_client import read_text

SCENARIO = "identity-at-scale"
PERSONA = "platform-team"
SCRIPT_NAME = "demo-identity-at-scale.sh"
CHECKPOINT_FILE = scenario_state_path(SCENARIO)
DEMO_ROOT = Path("/workspace/demo")
ROOT_TOKEN_FILE = DEMO_ROOT / "runtime" / "hashibank-vault" / "root-token"
VAULT_ADDR = "https://hashibank-vault:8200"
VAULT_CACERT = str(DEMO_ROOT / "config" / "tls" / "hashibank-root-ca.crt")

TRUST_DOMAIN = "spire.hashibank.demo"
NS = "fraud-ops"
SPIRE_NS = "spire-system"
SPIRE_SOCKET = "/run/spire/server/private/api.sock"
AGENT_SOCKET = "/run/spire/sockets/agent.sock"
NODE_ALIAS_ID = f"spiffe://{TRUST_DOMAIN}/k8s/vault-spiffe/nodes"
LEDGER_ID = f"spiffe://{TRUST_DOMAIN}/ns/{NS}/sa/ledger-sync"
PER_POD_MARKER = "/sa/ledger-sync/pod/"
REPLICAS = 5
POD_VAULT_ADDR = "https://host.docker.internal:18200"

STEPS = [
    DemoStep("x509-patterns", "Which X.509 pattern creates entities?", "entity-model"),
    DemoStep("id-design", "SPIFFE ID design sets entity cardinality", "entity-model"),
    DemoStep("front-doors", "One workload, two auth methods", "entity-hygiene"),
    DemoStep("policy-at-scale", "One role, one templated policy, one group", "authorization"),
    DemoStep("lifecycle", "Entities do not expire: find and clean stale ones", "governance"),
]


# --------------------------------------------------------------------------
# Plumbing
# --------------------------------------------------------------------------

def _api(method: str, path: str, body: dict | None = None, token: str | None = None) -> dict:
    response = requests.request(
        method,
        f"{VAULT_ADDR}/v1/{path}",
        headers={"X-Vault-Token": token or read_text(ROOT_TOKEN_FILE)},
        json=body,
        verify=VAULT_CACERT,
        timeout=30,
    )
    if response.status_code == 404:
        return {}
    if response.status_code >= 400:
        raise RuntimeError(f"{method} {path}: {response.status_code} {response.text}")
    return response.json() if response.content else {}


def _allowed(method: str, path: str, token: str) -> bool:
    response = requests.request(
        method, f"{VAULT_ADDR}/v1/{path}", headers={"X-Vault-Token": token}, verify=VAULT_CACERT, timeout=30
    )
    return response.status_code < 400


def _accessor(mount: str) -> str:
    return _api("GET", "sys/auth")["data"][f"{mount}/"]["accessor"]


def _entity_by_alias(mount: str, alias_name: str) -> dict:
    found = _api("POST", "identity/lookup/entity", {"alias_name": alias_name, "alias_mount_accessor": _accessor(mount)})
    return found.get("data") or {}


def _entities() -> dict:
    """id -> {name, aliases[{name, mount_path}]} for every entity."""
    listing = _api("LIST", "identity/entity/id")
    return (listing.get("data") or {}).get("key_info", {})


def _entities_with_alias(fragment: str) -> dict:
    return {
        entity_id: info
        for entity_id, info in _entities().items()
        if any(fragment in alias["name"] for alias in info.get("aliases") or [])
    }


def _kubectl(args: str) -> str:
    return run_captured(f"kubectl {args}")


def _spire(args: str) -> str:
    return _kubectl(
        f"exec -n {SPIRE_NS} spire-server-0 -c spire-server -- /opt/spire/bin/spire-server {args} -socketPath {SPIRE_SOCKET}"
    )


def _spire_entries() -> list[dict]:
    entries = json.loads(_spire("entry show -output json")).get("entries") or []
    return [
        {"id": entry["id"], "spiffe_id": f"spiffe://{entry['spiffe_id']['trust_domain']}{entry['spiffe_id']['path']}"}
        for entry in entries
    ]


def _ledger_pods() -> list[dict]:
    pods = json.loads(_kubectl(f"get pods -n {NS} -l app=ledger-sync -o json"))["items"]
    return [
        {"name": pod["metadata"]["name"], "uid": pod["metadata"]["uid"]}
        for pod in pods
        if not pod["metadata"].get("deletionTimestamp") and pod["status"].get("phase") == "Running"
    ]


def _scale_ledger(replicas: int) -> list[dict]:
    _kubectl(f"scale deployment/ledger-sync -n {NS} --replicas={replicas}")
    _kubectl(f"rollout status deployment/ledger-sync -n {NS} --timeout=180s")
    for _ in range(60):
        pods = _ledger_pods()
        if len(pods) == replicas and len(json.loads(_kubectl(f"get pods -n {NS} -l app=ledger-sync -o json"))["items"]) == replicas:
            return pods
        time.sleep(2)
    raise RuntimeError(f"ledger-sync did not settle at {replicas} replicas")


def _svid_login(pod: str, san_regex: str, role: str = "fraud-ops") -> dict:
    """Fetch SVIDs in the pod, pick the one whose URI SAN matches, log in with it."""
    script = f"""
d=$(mktemp -d)
for _ in $(seq 1 20); do
  spire-agent api fetch x509 -socketPath {AGENT_SOCKET} -write $d >/dev/null 2>&1 || true
  for c in $d/svid.*.pem; do
    [ -e "$c" ] || continue
    if openssl x509 -in "$c" -noout -ext subjectAltName | grep -Eq {shlex.quote(san_regex)}; then
      i=${{c##*/svid.}}; i=${{i%.pem}}
      curl --silent --show-error --cacert $VAULT_CACERT --cert $d/svid.$i.pem --key $d/svid.$i.key \\
        --request POST --data '{{"role": "{role}"}}' $VAULT_ADDR/v1/auth/spire/login
      exit 0
    fi
  done
  rm -f $d/*; sleep 2
done
echo '{{"errors": ["no SVID matching {san_regex}"]}}'
"""
    login = json.loads(_kubectl(f"exec -n {NS} {pod} -c workload -- bash -lc {shlex.quote(script)}"))
    if not login.get("auth"):
        raise RuntimeError(f"SVID login from {pod} failed: {login.get('errors')}")
    return login["auth"]


def _k8s_login(pod: str, role: str) -> dict:
    script = f"""
jq -nc --arg role {role} --arg jwt "$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" '{{role: $role, jwt: $jwt}}' \\
  | curl --silent --show-error --cacert $VAULT_CACERT --request POST --data @- $VAULT_ADDR/v1/auth/kubernetes/login
"""
    login = json.loads(_kubectl(f"exec -n {NS} {pod} -c workload -- bash -lc {shlex.quote(script)}"))
    if not login.get("auth"):
        raise RuntimeError(f"Kubernetes login from {pod} failed: {login.get('errors')}")
    return login["auth"]


def _entity_name(entity_id: str) -> str:
    return (_api("GET", f"identity/entity/id/{entity_id}").get("data") or {}).get("name", "?")


def _baseline() -> None:
    """Undo what earlier runs changed so every run tells the same story."""
    _scale_ledger(1)
    for entry in _spire_entries():
        if PER_POD_MARKER in entry["spiffe_id"]:
            _spire(f"entry delete -entryID {entry['id']}")
    stale = list(_entities_with_alias(PER_POD_MARKER))
    if stale:
        _api("POST", "identity/entity/batch-delete", {"entity_ids": stale})
    # fraud-scorer: remove any Kubernetes-auth alias or entity so the
    # duplicate appears again in the front-doors checkpoint.
    k8s_alias = f"{NS}/fraud-scorer"
    owner = _entity_by_alias("kubernetes", k8s_alias)
    if owner:
        if owner.get("name") == "fraud-scorer":
            for alias in owner.get("aliases") or []:
                if alias["mount_path"] == "auth/kubernetes/":
                    _api("DELETE", f"identity/entity-alias/id/{alias['id']}")
        else:
            _api("DELETE", f"identity/entity/id/{owner['id']}")


# --------------------------------------------------------------------------
# Checkpoints
# --------------------------------------------------------------------------

def x509_patterns_step(state: dict) -> dict:
    _baseline()

    # Pattern 1: Vault PKI issues the SVID (payments-api, Kubernetes auth).
    pki_script = f"""
for i in 1 2 3; do
  login=$(jq -nc --arg jwt "$(cat /var/run/secrets/kubernetes.io/serviceaccount/token)" '{{role: "payments-api", jwt: $jwt}}' \\
    | curl -s --cacert /var/run/hashibank/roots/hashibank-root-ca.crt -X POST --data @- {POD_VAULT_ADDR}/v1/auth/kubernetes/login)
  token=$(printf '%s' "$login" | jq -r .auth.client_token)
  curl -s --cacert /var/run/hashibank/roots/hashibank-root-ca.crt -H "X-Vault-Token: $token" -X POST \\
    -d '{{"uri_sans": "spiffe://hashibank.demo/ns/payments/sa/payments-api", "ttl": "5m"}}' \\
    {POD_VAULT_ADDR}/v1/pki/issue/payments-k8s-spiffe >/dev/null
  printf '%s\\n' "$(printf '%s' "$login" | jq -r .auth.entity_id)"
done
"""
    pki_entities = set(_kubectl(f"exec -n payments payments-api -- bash -lc {shlex.quote(pki_script)}").split())

    # Pattern 2: Vault as SPIRE's upstream root.
    spire_server = _api("GET", "identity/entity/name/spire-server").get("data") or {}
    workload_entries = [entry for entry in _spire_entries() if "/ns/" in entry["spiffe_id"]]

    # Pattern 3: SPIRE-issued SVID used to log in to Vault.
    svid_entities = {_svid_login("fraud-scorer", "sa/fraud-scorer$")["entity_id"] for _ in range(3)}

    table = [
        {
            "pattern": "Vault PKI issues the X.509-SVID",
            "activity": "3 logins + 3 certificates for payments-api",
            "vault_entities": len(pki_entities),
            "why": "the entity comes from the auth login; issuing certificates adds none",
        },
        {
            "pattern": "Vault is SPIRE's upstream root CA",
            "activity": f"SPIRE serves {len(workload_entries)} workload identities chained to Vault",
            "vault_entities": 1 if spire_server else 0,
            "why": f"only SPIRE server logs in ({spire_server.get('aliases', [{}])[0].get('name', '?')} on auth/kubernetes)",
        },
        {
            "pattern": "SPIRE SVID logs in to Vault",
            "activity": "3 logins from fraud-scorer",
            "vault_entities": len(svid_entities),
            "why": "one entity per SPIFFE ID per auth mount (per namespace); alias = SPIFFE ID",
        },
    ]
    print_json(
        "Three X.509 patterns, measured live",
        table,
        command="(pki issue x3) ; spire-server entry show ; (vault write auth/spire/login x3) ; vault read identity/entity/...",
    )
    summary = {row["pattern"]: row["vault_entities"] for row in table}
    record_step(state, STEPS, "x509-patterns", summary=summary)
    return summary


def id_design_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "id-design")

    run_text_command(
        f"Scale ledger-sync to {REPLICAS} replicas",
        f"kubectl scale deployment/ledger-sync -n {NS} --replicas={REPLICAS} && "
        f"kubectl rollout status deployment/ledger-sync -n {NS} --timeout=180s",
    )
    pods = _scale_ledger(REPLICAS)

    # Design 1: one SPIFFE ID per service (selectors k8s:ns + k8s:sa).
    per_service = [
        {"pod": pod["name"], "spiffe_id": LEDGER_ID, "entity": _entity_name(_svid_login(pod["name"], "sa/ledger-sync$")["entity_id"])}
        for pod in pods
    ]
    print_json(
        "Design 1: one SPIFFE ID per service. Five replicas log in",
        per_service,
        command=f"for pod in $(kubectl get pods -l app=ledger-sync -o name); do <login with {LEDGER_ID}>; done",
    )

    # Design 2: one SPIFFE ID per pod (selector k8s:pod-uid).
    for pod in pods:
        _spire(
            f"entry create -parentID {NODE_ALIAS_ID} -spiffeID {LEDGER_ID}/pod/{pod['name']} "
            f"-selector k8s:pod-uid:{pod['uid']} -x509SVIDTTL 900"
        )
    run_text_command(
        "Design 2: a registration entry per pod (selector k8s:pod-uid)",
        f"kubectl exec -n {SPIRE_NS} spire-server-0 -c spire-server -- "
        f"/opt/spire/bin/spire-server entry show -socketPath {SPIRE_SOCKET} "
        "| grep -E 'SPIFFE ID.*ledger-sync/pod|Selector.*pod-uid'",
    )
    per_pod = []
    for pod in pods:
        auth = _svid_login(pod["name"], "/pod/")
        per_pod.append({"pod": pod["name"], "spiffe_id": auth["metadata"]["spiffe_id"], "entity": _entity_name(auth["entity_id"])})
    print_json("Design 2: the same five replicas log in with per-pod IDs", per_pod)

    summary = {
        "per_service": {"spiffe_ids": 1, "vault_entities": len({row["entity"] for row in per_service})},
        "per_pod": {"spiffe_ids": REPLICAS, "vault_entities": len({row["entity"] for row in per_pod})},
        "client_count": "Each entity that logs in counts as one client for the month, so this is also the client delta.",
        "guidance": "Name the service, not the replica. Per-replica attribution belongs in audit logs and SVID serials.",
    }
    print_json(
        "Same workload, same traffic: the ID design decides the entity count",
        summary,
        command="vault list -detailed identity/entity/id | grep ledger-sync",
    )
    record_step(state, STEPS, "id-design", summary=summary)
    return summary


def front_doors_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "front-doors")

    spiffe_login = _svid_login("fraud-scorer", "sa/fraud-scorer$")
    k8s_login = _k8s_login("fraud-scorer", "fraud-scorer")
    before = [
        {"auth_method": "auth/spire (X.509-SVID)", "alias": spiffe_login["metadata"]["spiffe_id"],
         "entity": _entity_name(spiffe_login["entity_id"]), "entity_id": spiffe_login["entity_id"]},
        {"auth_method": "auth/kubernetes (service account token)",
         "alias": f"{k8s_login['metadata']['service_account_namespace']}/{k8s_login['metadata']['service_account_name']}",
         "entity": _entity_name(k8s_login["entity_id"]), "entity_id": k8s_login["entity_id"]},
    ]
    print_json("fraud-scorer logs in through two front doors: two entities, two clients", before)

    _api("POST", "identity/entity/merge",
         {"from_entity_ids": [k8s_login["entity_id"]], "to_entity_id": spiffe_login["entity_id"]})
    print_json(
        "Fold the duplicate into the named entity",
        {"merged": before[1]["entity"], "into": before[0]["entity"]},
        command=f"vault write identity/entity/merge from_entity_ids={k8s_login['entity_id']} "
        f"to_entity_id={spiffe_login['entity_id']}",
    )

    after_spiffe = _svid_login("fraud-scorer", "sa/fraud-scorer$")["entity_id"]
    after_k8s = _k8s_login("fraud-scorer", "fraud-scorer")["entity_id"]
    entity = _api("GET", f"identity/entity/id/{after_spiffe}")["data"]
    after = {
        "spiffe_login_entity": _entity_name(after_spiffe),
        "kubernetes_login_entity": _entity_name(after_k8s),
        "same_entity": after_spiffe == after_k8s,
        "aliases": [{"name": alias["name"], "mount_path": alias["mount_path"]} for alias in entity["aliases"]],
        "metadata": entity["metadata"],
        "note": "Both entity IDs are already in this month's activity log. Prevent it: "
                "onboarding creates the alias for every front door before the first login.",
    }
    print_json("Both logins now resolve to one entity", after, command="vault read identity/entity/name/fraud-scorer")
    summary = {"entities_before": len({row["entity_id"] for row in before}), "entities_after": 1 if after["same_entity"] else 2}
    record_step(state, STEPS, "front-doors", summary=summary)
    return summary


def policy_at_scale_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "policy-at-scale")

    role = _api("GET", "auth/spire/role/fraud-ops")["data"]
    policy = _api("GET", "sys/policy/fraud-ops-apps")["data"]["rules"]
    group = _api("GET", "identity/group/name/fraud-ops-db-readers")["data"]
    print_json(
        "One role for the namespace, one templated policy, one group",
        {
            "role auth/spire/role/fraud-ops": {
                "workload_id_patterns": role["workload_id_patterns"],
                "token_policies": role["token_policies"],
            },
            "policy fraud-ops-apps": policy.strip().splitlines(),
            "group fraud-ops-db-readers": {
                "policies": group["policies"],
                "members": sorted(_entity_name(member) for member in group["member_entity_ids"]),
            },
        },
        command="vault read auth/spire/role/fraud-ops; vault policy read fraud-ops-apps; vault read identity/group/name/fraud-ops-db-readers",
    )

    matrix = []
    for workload, pod, regex in (
        ("fraud-scorer", "fraud-scorer", "sa/fraud-scorer$"),
        ("ledger-sync", _ledger_pods()[0]["name"], "sa/ledger-sync$"),
    ):
        token = _svid_login(pod, regex)["client_token"]
        other = "ledger-sync" if workload == "fraud-scorer" else "fraud-scorer"
        matrix.append({
            "workload": workload,
            f"kv/apps/{workload}/config (own)": "allowed" if _allowed("GET", f"kv/data/apps/{workload}/config", token) else "denied",
            f"kv/apps/{other}/config": "allowed" if _allowed("GET", f"kv/data/apps/{other}/config", token) else "denied",
            "database/creds/fraud-readonly (group)": "allowed" if _allowed("GET", "database/creds/fraud-readonly", token) else "denied",
        })
    print_json(
        "Same role, same policy: access follows the entity name and group membership",
        matrix,
        command="VAULT_TOKEN=<workload token> vault kv get kv/apps/<name>/config ; vault read database/creds/fraud-readonly",
    )
    print_info(
        "Onboarding a new fraud-ops service = a SPIRE registration entry + a named entity (and group membership if it needs shared access).",
        "No new auth role. No new policy.",
    )
    summary = {"matrix": matrix}
    record_step(state, STEPS, "policy-at-scale", summary=summary)
    return summary


def lifecycle_step(state: dict) -> dict:
    require_step_dependencies(state, STEPS, "lifecycle")

    run_text_command(
        "Scale down: the per-pod replicas and their registration entries go away",
        f"kubectl scale deployment/ledger-sync -n {NS} --replicas=1",
    )
    _scale_ledger(1)
    for entry in _spire_entries():
        if PER_POD_MARKER in entry["spiffe_id"]:
            _spire(f"entry delete -entryID {entry['id']}")

    leftovers = _entities_with_alias(PER_POD_MARKER)
    print_json(
        "Vault still holds their entities: entities do not expire",
        [{"entity": info["name"], "alias": info["aliases"][0]["name"]} for info in leftovers.values()],
        command="vault list -detailed identity/entity/id | grep ledger-sync/pod",
    )

    # Hygiene job: an entity whose SPIFFE ID no longer exists in SPIRE is stale.
    registered = {entry["spiffe_id"] for entry in _spire_entries()}
    spire_accessor = _accessor("spire")
    stale = {
        entity_id: info
        for entity_id, info in _entities().items()
        if (spire_aliases := [a["name"] for a in info.get("aliases") or [] if a.get("mount_accessor") == spire_accessor])
        and not any(alias in registered for alias in spire_aliases)
    }
    print_json(
        "Hygiene job: compare Vault aliases with SPIRE registration entries (the source of truth)",
        {"registered_spiffe_ids": len(registered), "stale_entities": sorted(info["name"] for info in stale.values())},
        command="spire-server entry show -output json  vs  vault list -detailed identity/entity/id",
    )

    if stale:
        _api("POST", "identity/entity/batch-delete", {"entity_ids": list(stale)})
    remaining = _entities_with_alias(PER_POD_MARKER)

    start = datetime.now(timezone.utc).strftime("%Y-%m-01T00:00:00Z")
    end = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    export = requests.get(
        f"{VAULT_ADDR}/v1/sys/internal/counters/activity/export",
        params={"start_time": start, "end_time": end, "format": "json"},
        headers={"X-Vault-Token": read_text(ROOT_TOKEN_FILE)},
        verify=VAULT_CACERT,
        timeout=60,
    )
    export.raise_for_status()
    rows = [json.loads(line) for line in export.text.splitlines() if line.strip()]
    spire_rows = [
        {"entity_name": row["entity_name"] or "(entity since deleted or merged: still a client this month)",
         "alias": row["entity_alias_name"], "first_used": row["client_first_used_time"],
         "metadata": row.get("entity_metadata") or {}}
        for row in rows
        if row.get("mount_path") == "auth/spire/"
    ]
    print_json(
        "Activity export for this month, auth/spire clients (may lag up to 20 minutes)",
        spire_rows,
        command=f"vault read -format=json sys/internal/counters/activity/export start_time={start} end_time={end}",
    )

    summary = {
        "stale_entities_deleted": len(stale),
        "per_pod_entities_remaining": len(remaining),
        "note": "Cleanup keeps identity manageable. Clients already recorded this month stay counted.",
    }
    print_json("Result", summary)
    record_step(state, STEPS, "lifecycle", summary=summary, prepared_payload=summary)
    return summary


STEP_HANDLERS = {
    "x509-patterns": x509_patterns_step,
    "id-design": id_design_step,
    "front-doors": front_doors_step,
    "policy-at-scale": policy_at_scale_step,
    "lifecycle": lifecycle_step,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Managing identities and entities at scale.")
    parser.add_argument(
        "command",
        nargs="?",
        default="all",
        choices=[step.id for step in STEPS] + ["all", "status", "reset"],
    )
    args = parser.parse_args()

    try:
        if args.command == "reset":
            _baseline()
            reset_state(SCENARIO)
            print_reset(SCENARIO, str(CHECKPOINT_FILE), extra_lines=["Restored the baseline: ledger-sync at 1 replica, no per-pod entries or entities, fraud-scorer with one front door."])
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
