"""HTML dashboard and plain-English executive memo generator."""

from __future__ import annotations

import html
from pathlib import Path
from typing import Any

from .ledger import ConsultingLedger, default_state_dir


def _esc(val: object) -> str:
    return html.escape(str(val or ""))


def _score_color(score: int) -> str:
    if score >= 90:
        return "#16a34a"
    if score >= 70:
        return "#d97706"
    return "#dc2626"


def render_firm_dashboard_and_memo(
    ledger: ConsultingLedger,
    out_dir: Path | None = None,
) -> dict[str, Path]:
    target_dir = out_dir or default_state_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    snap = ledger.snapshot_all()

    sites = snap["sites"]
    findings = snap["findings"]
    proposals = snap["proposals"]
    open_f = [f for f in findings if f["status"] in ("OPEN", "REOPENED", "DISPATCHED")]
    closed_f = [f for f in findings if f["status"] == "VERIFIED_CLOSED"]
    reopened_f = [f for f in findings if f["status"] == "REOPENED"]
    auto_safe = [f for f in open_f if f["fix_lane"] == "AUTO_SAFE_MECHANICAL"]
    ceo_gate = [f for f in open_f if f["fix_lane"] != "AUTO_SAFE_MECHANICAL"]

    site_rows: list[str] = []
    for s in sites:
        sc = int(s["overall_perfection_score"])
        priv_tag = '<span class="chip">Private</span>' if s["is_private"] else '<span class="chip">Public</span>'
        disc_cell = "N/A (Private)" if s["is_private"] else f"{s['discovery_score']}/100"
        site_open = [f for f in open_f if f["site_slug"] == s["slug"]]
        p0 = sum(1 for f in site_open if f["severity"] == "P0")
        p1 = sum(1 for f in site_open if f["severity"] == "P1")
        site_rows.append(
            f"""
            <tr>
              <td><strong>{_esc(s['name'])}</strong> {priv_tag}<br><span class="muted">{_esc(s['url'])}</span></td>
              <td style="font-weight:800;font-size:19px;color:{_score_color(sc)}">{sc}/100</td>
              <td>{disc_cell}</td>
              <td>{s['ia_score']}/100</td>
              <td>{s['ux_score']}/100</td>
              <td>{s['trust_score']}/100</td>
              <td>{s['speed_score']}/100</td>
              <td><span style="color:#dc2626;font-weight:700">{p0} P0</span> · <span style="color:#d97706;font-weight:700">{p1} P1</span> · {len(site_open)} open</td>
            </tr>
            """
        )

    def _render_ticket_rows(items: list[dict[str, Any]], limit: int = 35) -> str:
        out: list[str] = []
        for f in items[:limit]:
            scol = {"P0": "#dc2626", "P1": "#d97706", "P2": "#2563eb", "P3": "#64748b"}.get(f["severity"], "#475569")
            lane_lbl = "Auto-Safe Mechanical" if f["fix_lane"] == "AUTO_SAFE_MECHANICAL" else "Decision Approval"
            out.append(
                f"""
                <tr>
                  <td><span class="badge" style="background:{scol}">{_esc(f['severity'])}</span><br><span class="muted">{_esc(f['status'])}</span></td>
                  <td><strong>{_esc(f['site_slug'])}</strong><br><span class="muted">{_esc(f['partner'])}</span></td>
                  <td><strong>{_esc(f['title'])}</strong><br><span class="muted">{_esc(f['actual'][:220])}</span></td>
                  <td><strong>{f['pie_score']}</strong><br><span class="muted">{lane_lbl}</span></td>
                  <td>{_esc(f['recommendation'][:220])}</td>
                </tr>
                """
            )
        return "".join(out) or '<tr><td colspan="5">Zero open items in this lane.</td></tr>'

    prop_cards: list[str] = []
    for p in proposals[:24]:
        prop_cards.append(
            f"""
            <article class="card">
              <div class="row-head">
                <span class="badge" style="background:#7c3aed">RESTRUCTURE PROPOSAL</span>
                <span class="chip">{_esc(p['site_slug'])}</span>
                <span class="chip">{_esc(p['partner'])}</span>
                <span class="chip">Effort: {_esc(p['effort'])}</span>
              </div>
              <h3>{_esc(p['title'])}</h3>
              <p><strong>Current Problem:</strong> {_esc(p['current_problem'])}</p>
              <p><strong>Proposed Shift:</strong> {_esc(p['proposed_shift'])}</p>
              <p><strong>Expected Impact:</strong> {_esc(p['expected_impact'])}</p>
            </article>
            """
        )

    html_doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>AI Consulting Firm - Case File Command Center</title>
<style>
  body {{ margin:0; padding:32px; font-family:-apple-system,BlinkMacSystemFont,'Inter',sans-serif; background:#f8fafc; color:#0f172a; line-height:1.5; }}
  .wrap {{ max-width:1280px; margin:0 auto; }}
  h1 {{ margin:0 0 6px; font-size:30px; letter-spacing:-0.02em; }}
  h2 {{ margin:28px 0 12px; font-size:20px; }}
  .muted {{ color:#64748b; font-size:12px; }}
  .kpis {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin:20px 0 26px; }}
  .kpi {{ background:#fff; border:1px solid #e2e8f0; border-radius:10px; padding:14px 16px; }}
  .kpi .lbl {{ font-size:11px; color:#64748b; text-transform:uppercase; letter-spacing:.04em; }}
  .kpi .val {{ font-size:24px; font-weight:800; margin-top:4px; }}
  table {{ width:100%; border-collapse:collapse; background:#fff; border:1px solid #e2e8f0; border-radius:12px; overflow:hidden; font-size:13px; margin-bottom:24px; }}
  th, td {{ padding:11px 12px; border-bottom:1px solid #e2e8f0; text-align:left; vertical-align:top; }}
  th {{ background:#f1f5f9; font-weight:700; }}
  .badge {{ color:#fff; font-size:11px; font-weight:700; padding:2px 8px; border-radius:999px; display:inline-block; }}
  .chip {{ background:#f1f5f9; color:#334155; font-size:11px; font-weight:600; padding:2px 7px; border-radius:6px; display:inline-block; }}
  .card {{ background:#fff; border:1px solid #e2e8f0; border-radius:12px; padding:16px 20px; margin-bottom:14px; }}
  .row-head {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; margin-bottom:6px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>AI Consulting Firm - Case File Command Center</h1>
  <p class="muted">Persistent Case File · Updated {_esc(snap['generated_at'])} · 13 Specialist Partners (Read-Only Auditors + Closed-Loop Verification)</p>

  <section class="kpis">
    <div class="kpi"><div class="lbl">Sites Tracked</div><div class="val">{len(sites)}</div></div>
    <div class="kpi"><div class="lbl">Open Findings</div><div class="val" style="color:#dc2626">{len(open_f)}</div></div>
    <div class="kpi"><div class="lbl">Auto-Safe Fix Lane</div><div class="val" style="color:#2563eb">{len(auto_safe)}</div></div>
    <div class="kpi"><div class="lbl">Approval Lane</div><div class="val" style="color:#d97706">{len(ceo_gate)}</div></div>
    <div class="kpi"><div class="lbl">Restructure Proposals</div><div class="val" style="color:#7c3aed">{len(proposals)}</div></div>
    <div class="kpi"><div class="lbl">Verified Closed</div><div class="val" style="color:#16a34a">{len(closed_f)}</div></div>
    <div class="kpi"><div class="lbl">Auto-Reopened</div><div class="val" style="color:#dc2626">{len(reopened_f)}</div></div>
  </section>

  <h2>Portfolio Scorecard</h2>
  <table>
    <thead><tr><th>Site</th><th>Overall</th><th>Discovery</th><th>IA &amp; Lists</th><th>UX &amp; CRO</th><th>Trust &amp; Copy</th><th>Speed</th><th>Open Backlog</th></tr></thead>
    <tbody>{''.join(site_rows) or '<tr><td colspan="8">No sites registered yet.</td></tr>'}</tbody>
  </table>

  <h2>Structural Restructure Proposals ({len(proposals)})</h2>
  {''.join(prop_cards) if prop_cards else '<div class="card">No restructure proposals filed yet.</div>'}

  <h2>Lane 1: Safe Mechanical Fix Queue ({len(auto_safe)})</h2>
  <table>
    <thead><tr><th>Sev / State</th><th>Site / Partner</th><th>Issue</th><th>PIE Score</th><th>Safe Mechanical Fix</th></tr></thead>
    <tbody>{_render_ticket_rows(auto_safe, 30)}</tbody>
  </table>

  <h2>Lane 2: Product / UX / Copy Fixes ({len(ceo_gate)})</h2>
  <table>
    <thead><tr><th>Sev / State</th><th>Site / Partner</th><th>Issue</th><th>PIE Score</th><th>Recommended Action</th></tr></thead>
    <tbody>{_render_ticket_rows(ceo_gate, 45)}</tbody>
  </table>
</div>
</body>
</html>"""

    html_path = target_dir / "consulting_dashboard.html"
    html_path.write_text(html_doc, encoding="utf-8")

    md_lines = [
        "# Managing Partner Executive Memo",
        f"_Updated {snap['generated_at']} · Persistent Firm Case File_",
        "",
        "## Scorecard",
        "",
        "| Site | Overall | Discovery | IA & Lists | UX & CRO | Trust & Copy | Speed | Open Issues |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in sites:
        site_open = [f for f in open_f if f["site_slug"] == s["slug"]]
        disc = "Private" if s["is_private"] else f"{s['discovery_score']}/100"
        md_lines.append(
            f"| **{s['name']}** | **{s['overall_perfection_score']}/100** | {disc} | {s['ia_score']}/100 | "
            f"{s['ux_score']}/100 | {s['trust_score']}/100 | {s['speed_score']}/100 | {len(site_open)} |"
        )

    md_lines.extend(["", "## Top Impact-Ranked Issues", ""])
    if open_f:
        for f in open_f[:25]:
            lane = "Auto-Safe" if f["fix_lane"] == "AUTO_SAFE_MECHANICAL" else "Decision Gate"
            md_lines.append(f"- **[{f['severity']} · {f['site_slug']} · {lane}]** {f['title']} - {f['recommendation']}")
    else:
        md_lines.append("- Zero open findings.")

    memo_path = target_dir / "weekly_partner_memo_latest.md"
    memo_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return {"html": html_path, "memo": memo_path}
