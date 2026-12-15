# ai-consulting-firm

13-seat read-only AI product, UX, IA, SEO/GEO, copy, trust, pricing, and verification council backed by a persistent SQLite Case File.

Zero external dependencies (Python 3.11+ stdlib + `sqlite3`).

## Why this exists

Most AI code reviews reset to zero every time you open a new chat window, and builder agents routinely claim a bug is "fixed" without proving it live.

`ai-consulting-firm` separates **read-only auditors** from **builders** and enforces a strict closed-loop ticket lifecycle:

```mermaid
flowchart LR
  OPEN["OPEN Finding<br/>(PIE 1-10 Scored)"] --> FIX["Builder: mark-fixed<br/>(FIXED_UNVERIFIED)"]
  FIX --> RETEST{"Independent Auditor<br/>Live Re-Check"}
  RETEST -- Still Present --> REOPEN["REOPENED<br/>(reopen_count += 1)"]
  RETEST -- Gone --> CLOSED["VERIFIED_CLOSED"]
  CLOSED -. Regression Observed Later .-> REOPEN
```

## The 13 Read-Only Partner Agents (`agents/*.md`)

- **Discovery & Reach:** `seo-geo-partner`, `distribution-partner`
- **Structure & UX:** `ia-architect`, `cro-ux-partner`, `speed-mobile-partner`, `design-director`
- **Conversion & Trust:** `copy-clarity-editor`, `trust-red-teamer`, `onboarding-zero-ticket`, `competitive-shopper`
- **Economics & Verification:** `pricing-architect`, `mbb-auditor`, `cold-critic`

## Quickstart

```bash
git clone https://github.com/shinnjr/ai-consulting-firm.git
cd ai-consulting-firm
pip install -e .

# Initialize the persistent case file with your sites
consulting-firm init --sites examples/sites.example.json

# Log a finding, mark it fixed, and enforce live verification
consulting-firm add-finding --site acme-app --partner seo-geo-partner --discipline SEO_GEO --severity P1 --title "Missing /llms.txt"
consulting-firm mark-fixed CF-... --sha a1b2c3d
consulting-firm reconcile --site acme-app --disciplines SEO_GEO

# Render HTML command center + Markdown executive memo
consulting-firm dashboard
```

## Verification

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

All Rights Reserved (Source-Available, View-Only). See [LICENSE](LICENSE).
