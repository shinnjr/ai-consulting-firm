"""Unit and hygiene tests for ai-consulting-firm."""

from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from consulting_firm import (
    ConsultingLedger,
    cli,
    load_sites_config,
    render_firm_dashboard_and_memo,
)


class TestConsultingFirm(unittest.TestCase):
    def test_closed_loop_finding_lifecycle_and_dashboard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            db_path = tmp / "ledger.sqlite"
            ledger = ConsultingLedger(db_path)

            sites = load_sites_config(ROOT / "examples" / "sites.example.json")
            self.assertEqual(len(sites), 2)
            ledger.register_sites(sites)

            fid, ev1 = ledger.upsert_finding(
                site_slug="acme-app",
                partner="seo-geo-partner",
                discipline="SEO_GEO",
                severity="P1",
                title="Missing /llms.txt",
                route="/llms.txt",
                recommendation="Serve plain-text /llms.txt at root",
                fix_lane="AUTO_SAFE_MECHANICAL",
            )
            self.assertEqual(ev1, "opened")

            sc_open = ledger.recompute_site_scorecard("acme-app")
            self.assertLess(sc_open["discovery_score"], 100)

            self.assertTrue(ledger.mark_fixed_unverified(fid, git_sha="abc1234"))
            _, ev_reopen = ledger.upsert_finding(
                site_slug="acme-app",
                partner="seo-geo-partner",
                discipline="SEO_GEO",
                severity="P1",
                title="Missing /llms.txt",
                route="/llms.txt",
            )
            self.assertEqual(ev_reopen, "reopened")

            ledger.mark_fixed_unverified(fid, git_sha="def5678")
            closed, _ = ledger.reconcile_retest_closures("acme-app", {"SEO_GEO"}, set())
            self.assertEqual(closed, 1)

            sc_fixed = ledger.recompute_site_scorecard("acme-app")
            self.assertEqual(sc_fixed["discovery_score"], 100)

            pid = ledger.upsert_restructure_proposal(
                site_slug="acme-app",
                partner="ia-architect",
                title="Flatten navigation to 5 top links",
                current_problem="11 header links split buyer focus",
                proposed_shift="Group utilities under /docs",
                expected_impact="Higher sandbox starts",
            )
            self.assertTrue(pid.startswith("RP-"))

            rc = cli.main(["--db", str(db_path), "add-finding", "--site", "acme-app", "--partner", "cro-ux-partner", "--discipline", "UX_JOURNEY", "--title", "Slow filter"])
            self.assertEqual(rc, 0)

            out = render_firm_dashboard_and_memo(ledger, out_dir=tmp / "out")
            html_out = out["html"].read_text(encoding="utf-8")
            self.assertIn("Slow filter", html_out)
            self.assertIn(">Verified Closed</div><div class=\"val\" style=\"color:#16a34a\">1</div>", html_out)
            self.assertIn("Acme App", out["memo"].read_text(encoding="utf-8"))
            self.assertEqual(len(json.loads(ledger.snapshot_all()["findings"][0]["evidence_json"])), 0)

    def test_all_13_agents_exist_and_repo_hygiene(self) -> None:
        agent_files = sorted((ROOT / "agents").glob("*.md"))
        self.assertEqual(len(agent_files), 13)
        for af in agent_files:
            content = af.read_text(encoding="utf-8")
            self.assertTrue(content.startswith("---\nname:"), f"Missing frontmatter in {af}")

        secret_patterns = (
            re.compile(r"\x2fUsers\x2f[A-Za-z0-9._-]+"),
            re.compile(r"\b100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+\b"),
            re.compile(r"\b(?:sk_live|sk_test|gho_|ghp_|xoxb-|AKIA)[A-Za-z0-9_-]{8,}\b"),
        )
        for path in ROOT.rglob("*"):
            if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn("\u2014", text, f"Em-dash found in {path}")
            self.assertNotIn("\u2013", text, f"En-dash found in {path}")
            for pat in secret_patterns:
                m = pat.search(text)
                if m is not None:
                    self.fail(f"Disallowed literal {m.group(0)!r} found in {path}")


if __name__ == "__main__":
    unittest.main()
