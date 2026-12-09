# Architecture Site

A single-page, zero-dependency architecture guide for **Vault as Control Plane for SPIFFE Identities**. The site is designed for GitHub Pages: one HTML file plus diagram images, no build step, IBM Carbon-influenced page chrome, and inline SVG anchor visuals.

## Serve locally

```bash
python3 -m http.server --directory docs 8080
# open http://localhost:8080
```

You can also open `index.html` directly in a browser, but a local server is better for keyboard interactions and future asset additions.

## Scope

The site follows the demo order:

1. Problem
2. Foundations, with the demo architecture diagram
3. A. Attestation to access: SPIRE X.509-SVID, Vault root of trust, dynamic database credentials
4. B. No app code: spiffe-helper and Vault Agent SPIFFE auto-auth
5. C. Vault-issued JWT-SVID validated by a downstream API
6. E. Vault PKI X.509-SVIDs for zero-trust mTLS
7. D. Identities and entities at scale
8. F. Just-in-time database credentials
9. AWS web identity federation as a follow-on pattern
10. Runbook

## Editing

Everything is inline in `index.html`:

- CSS in `<style>`
- SVGs in markup
- behavior in a single `<script>`

The A, B, D and F sequence diagrams and the architecture diagram are PNG copies in `docs/assets/`, rendered from the SVGs in `media/` (an SVG loaded through `<img>` cannot fetch its web fonts). Re-render them when a diagram changes. No bundler, no framework.
