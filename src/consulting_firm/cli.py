"""CLI entrypoint for ai-consulting-firm."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .dashboard import render_firm_dashboard_and_memo
from .ledger import (
    ConsultingLedger,
    default_ledger_path,
    default_state_dir,
    load_sites_config,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Persistent case file CLI for 13-seat AI consulting council")
    ap.add_argument("--db", type=Path, default=None, help="Path to consulting_ledger.sqlite")
    ap.add_argument("--state-dir", type=Path, default=None, help="Directory for HTML dashboard & memo")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize ledger DB and optionally load sites JSON")
    p_init.add_argument("--sites", type=Path, default=None)

    p_reg = sub.add_parser("register-site", help="Register or update a site in the ledger")
    p_reg.add_argument("slug")
    p_reg.add_argument("name")
    p_reg.add_argument("url")
    p_reg.add_argument("--private", action="store_true")

    p_add = sub.add_parser("add-finding", help="Log an audit finding into the case file")
    p_add.add_argument("--site", required=True)
    p_add.add_argument("--partner", required=True)
    p_add.add_argument("--discipline", required=True)
    p_add.add_argument("--severity", default="P1")
    p_add.add_argument("--title", required=True)
    p_add.add_argument("--route", default="/")
    p_add.add_argument("--recommendation", default="")
    p_add.add_argument("--fix-lane", default="CEO_APPROVAL_REQUIRED")

    p_fix = sub.add_parser("mark-fixed", help="Mark finding FIXED_UNVERIFIED awaiting independent re-test")
    p_fix.add_argument("finding_id")
    p_fix.add_argument("--sha", default="")

    p_rec = sub.add_parser("reconcile", help="Re-verify FIXED_UNVERIFIED findings against observed live IDs")
    p_rec.add_argument("--site", required=True)
    p_rec.add_argument("--disciplines", required=True, help="Comma-separated disciplines checked")
    p_rec.add_argument("--observed", default="", help="Comma-separated finding IDs still observed live")

    sub.add_parser("status", help="Print JSON summary of tracked sites and open findings")
    sub.add_parser("dashboard", help="Render HTML command center and markdown memo")

    args = ap.parse_args(argv)
    db_path = args.db or (args.state_dir / "consulting_ledger.sqlite" if args.state_dir else default_ledger_path())
    ledger = ConsultingLedger(db_path)

    if args.cmd == "init":
        cnt = 0
        if args.sites:
            cnt = ledger.register_sites(load_sites_config(args.sites))
        print(json.dumps({"ok": True, "db_path": str(ledger.db_path), "sites_registered": cnt}))
        return 0

    if args.cmd == "register-site":
        ledger.upsert_site(args.slug, args.name, args.url, is_private=args.private)
        print(json.dumps({"ok": True, "slug": args.slug}))
        return 0

    if args.cmd == "add-finding":
        fid, ev = ledger.upsert_finding(
            site_slug=args.site,
            partner=args.partner,
            discipline=args.discipline,
            severity=args.severity,
            title=args.title,
            route=args.route,
            recommendation=args.recommendation,
            fix_lane=args.fix_lane,
        )
        ledger.recompute_site_scorecard(args.site)
        print(json.dumps({"finding_id": fid, "event": ev}))
        return 0

    if args.cmd == "mark-fixed":
        ok = ledger.mark_fixed_unverified(args.finding_id, git_sha=args.sha)
        print(json.dumps({"ok": ok, "finding_id": args.finding_id, "status": "FIXED_UNVERIFIED" if ok else "NOT_FOUND"}))
        return 0 if ok else 1

    if args.cmd == "reconcile":
        discs = {d.strip().upper() for d in args.disciplines.split(",") if d.strip()}
        obs = {x.strip() for x in args.observed.split(",") if x.strip()}
        closed, reopened = ledger.reconcile_retest_closures(args.site, discs, obs)
        sc = ledger.recompute_site_scorecard(args.site)
        print(json.dumps({"verified_closed": closed, "reopened": reopened, "scorecard": sc}))
        return 0

    if args.cmd == "status":
        print(json.dumps(ledger.snapshot_all(), indent=2))
        return 0

    out_dir = args.state_dir or default_state_dir()
    paths = render_firm_dashboard_and_memo(ledger, out_dir=out_dir)
    print(json.dumps({"html": str(paths["html"]), "memo": str(paths["memo"])}))
    return 0
