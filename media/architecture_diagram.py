#!/usr/bin/env python3
"""Generate the demo architecture diagram (media/demo-architecture.svg).

Same visual language as media/sequence_diagrams.py: white background, blue
left rail, IBM Plex, Carbon colours, numbered connection badges and a mono
footer. Vault and Postgres run in Docker Compose on the host; SPIRE and every
workload run in the kind cluster.

Usage:
    python3 media/architecture_diagram.py
"""
from __future__ import annotations

import html
from pathlib import Path

OUT = Path(__file__).resolve().parent / "demo-architecture.svg"

INK = "#161616"
SUBTLE = "#525252"
RAIL = "#0f62fe"
BORDER = "#c6c6c6"
VAULT = "#8a3ffc"
SPIRE = "#ff832b"
WORKLOAD = "#0f62fe"
DATA = "#007d79"
BLUE = "#0043ce"

W, H = 1600, 1000
parts: list[str] = []


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def text(x, y, value, *, size=15, weight=400, fill=INK, mono=False, anchor="start", italic=False):
    family = "IBM Plex Mono" if mono else "IBM Plex Sans"
    style = ' font-style="italic"' if italic else ""
    parts.append(
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{style}>{esc(value)}</text>'
    )


def frame(x, y, w, h, label, sub="", *, dashed=False, color=BORDER):
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{color}" stroke-width="1.5"{dash}/>')
    text(x + 16, y + 26, label, size=14, weight=600, fill=SUBTLE)
    if sub:
        text(x + w - 16, y + 26, sub, size=12, fill=SUBTLE, mono=True, anchor="end")


def card(x, y, w, h, title, sub, color, *, tags=""):
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ffffff" stroke="{color}" stroke-width="2"/>')
    parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="6" fill="{color}"/>')
    text(x + 16, y + 34, title, size=17, weight=600)
    for i, line in enumerate(sub if isinstance(sub, list) else [sub]):
        text(x + 16, y + 58 + i * 20, line, size=12, fill=SUBTLE, mono=True)
    if tags:
        badge_x = x + w - 14
        for tag in reversed(tags):
            parts.append(f'<rect x="{badge_x - 24}" y="{y + h - 38}" width="24" height="24" fill="{INK}"/>')
            text(badge_x - 12, y + h - 21, tag, size=13, weight=600, fill="#ffffff", anchor="middle")
            badge_x -= 30


def badge(x, y, n):
    parts.append(f'<circle cx="{x}" cy="{y}" r="13" fill="{RAIL}"/>')
    text(x, y + 5, str(n), size=13, weight=700, fill="#ffffff", anchor="middle")


def arrow(d, *, dashed=False, color=INK):
    dash = ' stroke-dasharray="7 5"' if dashed else ""
    parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#arrow)"/>')


# ---- page chrome ------------------------------------------------------------
parts.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="#ffffff"/>')
parts.append(f'<rect x="0" y="0" width="6" height="{H}" fill="{RAIL}"/>')
text(48, 62, "Demo architecture: Vault and SPIRE in Kubernetes", size=30, weight=700)
text(48, 96, "Vault and Postgres run in Docker Compose on the host; SPIRE and every workload run in a kind cluster", size=17, fill=SUBTLE)
parts.append(f'<rect x="48" y="112" width="80" height="4" fill="{RAIL}"/>')

# ---- host: Docker Compose ---------------------------------------------------
frame(48, 150, 476, 790, "Docker Compose on the host")
card(72, 192, 428, 470, "Vault Enterprise", "hashibank-vault, https://localhost:18200", VAULT)
mounts = [
    ("spire-pki", "SPIRE's upstream root CA"),
    ("auth/spire", "logins with SPIRE SVIDs"),
    ("auth/kubernetes", "service account logins"),
    ("pki", "X.509-SVIDs for hashibank.demo"),
    ("spiffe", "JWT-SVIDs with business claims"),
    ("database", "dynamic Postgres users"),
    ("identity", "named entities, aliases, groups"),
]
MOUNT_Y = {}
for i, (path, what) in enumerate(mounts):
    my = 276 + i * 52
    MOUNT_Y[path] = my + 20
    parts.append(f'<rect x="92" y="{my}" width="388" height="40" fill="#f4f4f4"/>')
    text(106, my + 25, path, size=14, weight=500, mono=True)
    text(250, my + 25, what, size=13, fill=SUBTLE)
card(72, 686, 428, 104, "Postgres", ["127.0.0.1:15432", "fraud_alerts, customer_relationships"], DATA)
card(72, 814, 428, 104, "demo-tools", ["runs the scenario scripts", "vault, kubectl and SPIRE CLIs"], SUBTLE)

# ---- kind cluster -----------------------------------------------------------
frame(600, 150, 952, 790, "kind cluster", "vault-spiffe")

frame(624, 192, 904, 150, "spire-system", "trust domain spire.hashibank.demo", dashed=True, color=SPIRE)
card(648, 232, 420, 92, "SPIRE server", ["StatefulSet, UpstreamAuthority vault", "bundle endpoint, host port 18444"], SPIRE)
card(1092, 232, 412, 92, "SPIRE agent", ["DaemonSet, k8s_psat node attestation", "k8s workload attestor, Workload API"], SPIRE)

frame(624, 362, 904, 236, "fraud-ops", "SPIFFE IDs from SPIRE", dashed=True, color=SPIRE)
card(648, 402, 262, 176, "fraud-scorer", ["X.509-SVID", "mTLS login to Vault", "dynamic DB user"], WORKLOAD, tags="AD")
card(926, 402, 320, 176, "fraud-reporter", ["spiffe-helper: JWT-SVID", "vault-agent: auto-auth,", "  renders db.json", "app: reads the file"], WORKLOAD, tags="B")
card(1262, 402, 242, 176, "ledger-sync", ["1 to 5 replicas", "per-service vs", "per-pod SPIFFE IDs"], WORKLOAD, tags="D")

frame(624, 618, 440, 196, "payments", "hashibank.demo", dashed=True, color=VAULT)
card(648, 658, 192, 136, "payments-api", ["Vault PKI", "X.509-SVID"], WORKLOAD, tags="E")
card(856, 658, 184, 136, "mtls-backend", ["Vault PKI", "X.509-SVID"], WORKLOAD, tags="E")
arrow("M 840 740 L 852 740", color=BLUE)

frame(1088, 618, 440, 196, "assistants", "hashibank.demo", dashed=True, color=VAULT)
card(1112, 658, 216, 136, "relationship-assistant", ["JWT-SVID from Vault", "JIT DB credentials"], WORKLOAD, tags="CF")
card(1344, 658, 160, 136, "jwt-consumer", ["checks JWT-SVID", "via JWKS"], WORKLOAD, tags="C")

# Connections legend inside the cluster frame.
legend = [
    "SPIRE server logs in with auth/kubernetes; Vault spire-pki signs its intermediate CA",
    "Vault fetches the SPIRE bundle to verify SVIDs presented to auth/spire",
    "fraud-ops pods log in to auth/spire with their SVIDs",
    "payments and assistants pods log in to auth/kubernetes with service account tokens",
    "Pods reach Vault and Postgres through host.docker.internal",
]
for i, line in enumerate(legend):
    ly = 846 + i * 18
    text(640, ly, f"{i + 1}  {line}", size=12, fill=SUBTLE, mono=True)

# ---- connections across the host / cluster boundary -------------------------
arrow(f"M 648 262 C 580 262, 560 {MOUNT_Y['spire-pki']}, 504 {MOUNT_Y['spire-pki']}")
badge(574, 268, 1)
arrow(f"M 504 {MOUNT_Y['auth/spire'] - 6} C 570 {MOUNT_Y['auth/spire'] - 6}, 590 304, 644 304", dashed=True, color=SUBTLE)
badge(560, 318, 2)
arrow(f"M 624 470 C 560 470, 560 {MOUNT_Y['auth/spire'] + 6}, 504 {MOUNT_Y['auth/spire'] + 6}")
badge(560, 420, 3)
arrow(f"M 624 700 C 560 700, 560 {MOUNT_Y['auth/kubernetes']}, 504 {MOUNT_Y['auth/kubernetes']}")
badge(560, 560, 4)
arrow("M 624 770 C 570 770, 560 738, 504 738", dashed=True, color=SUBTLE)
badge(566, 760, 5)

text(48, 972, "SPIRE attests and issues identities; Vault is SPIRE's root of trust, verifies its SVIDs and brokers access", size=12, fill=SUBTLE, mono=True)

defs = (
    "<defs><style type=\"text/css\"><![CDATA[@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700"
    "&family=IBM+Plex+Mono:wght@400;500&display=swap');]]></style>"
    '<marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
    f'<path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>'
)
svg = (
    f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
    'aria-label="Demo architecture: Vault and Postgres in Docker Compose, SPIRE and the workloads in a kind cluster">\n'
    + defs + "\n" + "\n".join(parts) + "\n</svg>\n"
)
OUT.write_text(svg, encoding="utf-8")
print(f"wrote {OUT.name}")
