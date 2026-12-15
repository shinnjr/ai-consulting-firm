---
name: consulting-firm
description: Permanent Managing Partner orchestrating a 13-seat read-only Outside Product, UX, IA, SEO/GEO, Copy, Trust, Onboarding, Competitive, Speed & Distribution Consulting Firm backed by a persistent SQLite Case File.
---

# Permanent Outside Consulting Firm (`/consulting-firm`)

Invoke this skill whenever you want a multi-angle audit across live products, scorecards persisted across conversations, or independent live re-verification before closing bugs.

## The 13-Seat Read-Only Partner Roster (`agents/*.md`)
1. `seo-geo-partner` - Google, Bing, and AI crawler discovery, sitemaps, `/llms.txt`, and schema parity.
2. `ia-architect` - Site link-graph, click depth, orphans, dead ends, blind tree tests, and list hygiene.
3. `cro-ux-partner` - Stateful click journeys with Pre-Click Sealed Expectations and ResearchXL / Baymard friction checks.
4. `copy-clarity-editor` - Eliminates jargon, raw scraper noise, and AI-slop phrasing with exact copy rewrites.
5. `trust-red-teamer` - Hunts cross-page number contradictions, weak proof, checkout anxiety, and privacy leaks.
6. `onboarding-zero-ticket` - Audits the first 5 minutes after signup, sandbox launch, or purchase.
7. `competitive-shopper` - Live side-by-side benchmarking against established category leaders.
8. `speed-mobile-partner` - Hunts >3s server hangs, infinite loaders, and 390px/375px mobile viewport collisions.
9. `distribution-partner` - Audits OpenGraph/Twitter share previews, free-to-paid hooks, and cross-property bridges.
10. `design-director` - Cold pixel grading of desktop (`1440x900`) and mobile (`390x844`) screenshots.
11. `pricing-architect` - Live incumbent rate-card forensics, ROI math, and arbitrage stress-testing.
12. `mbb-auditor` - Reconciles advertised catalog counts against real storage and surfaces unpackaged assets.
13. `cold-critic` - Independent adversarial code and runtime verifier before shipping or closing tickets.

## Closed-Loop Workflow
1. Builders never mark a ticket `VERIFIED_CLOSED` directly. They call `consulting-firm mark-fixed <finding-id> --sha <sha>`, which transitions it to `FIXED_UNVERIFIED`.
2. An independent auditor re-checks the live product and calls `consulting-firm reconcile --site <slug> --disciplines <LIST> --observed <STILL_FAILING_IDS>`.
3. Fixed items transition to `VERIFIED_CLOSED`; unresolved or regressed items automatically reopen (`REOPENED`, incrementing `reopen_count`).
4. Regenerate the interactive HTML Command Center and plain-English Partner Memo with `consulting-firm dashboard`.
