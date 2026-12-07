#!/usr/bin/env python3
"""Workload onboarding helpers for the demo bootstrap (stdlib only).

What an onboarding pipeline does before a workload's first login:

  onboard  create or name the entity and attach an alias per auth mount
  group    keep an identity group's policies and member entities in sync

Reads VAULT_ADDR, VAULT_CACERT and VAULT_TOKEN from the environment.
"""
from __future__ import annotations

import argparse
import json
import os
import ssl
import sys
import urllib.error
import urllib.request


def _api(method: str, path: str, body: dict | None = None) -> dict:
    url = f"{os.environ['VAULT_ADDR'].rstrip('/')}/v1/{path}"
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("X-Vault-Token", os.environ["VAULT_TOKEN"])
    context = ssl.create_default_context(cafile=os.environ.get("VAULT_CACERT"))
    try:
        with urllib.request.urlopen(request, context=context) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return {}
        raise SystemExit(f"{method} {path}: {exc.code} {exc.read().decode()}") from exc
    return json.loads(raw) if raw else {}


def _accessor(mount: str) -> str:
    mounts = _api("GET", "sys/auth")["data"]
    return mounts[f"{mount.strip('/')}/"]["accessor"]


def onboard(name: str, aliases: list[str], metadata: dict[str, str]) -> str:
    """Make sure entity `name` exists, carries `metadata`, and owns every alias.

    aliases are "mount=alias_name". If a login already created an unnamed
    entity for one of the aliases, that entity is renamed instead.
    """
    resolved = [(_accessor(item.split("=", 1)[0]), item.split("=", 1)[1]) for item in aliases]

    entity_id = (_api("GET", f"identity/entity/name/{name}").get("data") or {}).get("id")
    if not entity_id:
        for accessor, alias_name in resolved:
            found = _api("POST", "identity/lookup/entity", {"alias_name": alias_name, "alias_mount_accessor": accessor})
            if found.get("data"):
                entity_id = found["data"]["id"]
                break

    if entity_id:
        _api("POST", f"identity/entity/id/{entity_id}", {"name": name, "metadata": metadata})
    else:
        entity_id = _api("POST", "identity/entity", {"name": name, "metadata": metadata})["data"]["id"]

    for accessor, alias_name in resolved:
        found = _api("POST", "identity/lookup/entity", {"alias_name": alias_name, "alias_mount_accessor": accessor})
        owner = (found.get("data") or {}).get("id")
        if owner == entity_id:
            continue
        if owner:
            # A login created a separate entity for this alias: fold it in.
            _api("POST", "identity/entity/merge", {"from_entity_ids": [owner], "to_entity_id": entity_id})
        else:
            _api("POST", "identity/entity-alias", {"name": alias_name, "canonical_id": entity_id, "mount_accessor": accessor})
    return entity_id


def group(name: str, policies: list[str], members: list[str]) -> str:
    member_ids = []
    for member in members:
        entity = _api("GET", f"identity/entity/name/{member}").get("data")
        if not entity:
            raise SystemExit(f"entity {member} does not exist; onboard it first")
        member_ids.append(entity["id"])
    response = _api("POST", f"identity/group/name/{name}", {"type": "internal", "policies": policies, "member_entity_ids": member_ids})
    return (response.get("data") or {}).get("id") or _api("GET", f"identity/group/name/{name}")["data"]["id"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    onboard_parser = sub.add_parser("onboard")
    onboard_parser.add_argument("--name", required=True)
    onboard_parser.add_argument("--alias", action="append", default=[], help="mount=alias_name, repeatable")
    onboard_parser.add_argument("--meta", action="append", default=[], help="key=value, repeatable")

    group_parser = sub.add_parser("group")
    group_parser.add_argument("--name", required=True)
    group_parser.add_argument("--policy", action="append", default=[])
    group_parser.add_argument("--member", action="append", default=[])

    args = parser.parse_args()
    if args.command == "onboard":
        metadata = dict(item.split("=", 1) for item in args.meta)
        print(onboard(args.name, args.alias, metadata))
    else:
        print(group(args.name, args.policy, args.member))


if __name__ == "__main__":
    sys.exit(main())
