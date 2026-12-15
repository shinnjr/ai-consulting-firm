"""Persistent SQLite case-file ledger with PIE scoring and closed-loop verification."""

from __future__ import annotations

import hashlib
import json
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def default_state_dir() -> Path:
    raw = os.environ.get("CONSULTING_FIRM_STATE_DIR", "").strip()
    if raw:
        return Path(os.path.expanduser(raw)).resolve()
    return Path.home().resolve() / ".local" / "state" / "ai-consulting-firm"


def default_ledger_path() -> Path:
    return default_state_dir() / "consulting_ledger.sqlite"


@dataclass(frozen=True)
class SiteTarget:
    slug: str
    name: str
    url: str
    repo_path: str = ""
    is_private: bool = False
    competitors: tuple[str, ...] = ()
    core_buyer: str = ""


def load_sites_config(path: Path) -> list[SiteTarget]:
    if not path.is_file():
        return []
    raw = json.loads(path.read_text(encoding="utf-8"))
    out: list[SiteTarget] = []
    for item in raw if isinstance(raw, list) else []:
        if not isinstance(item, dict) or not item.get("slug") or not item.get("url"):
            continue
        out.append(
            SiteTarget(
                slug=str(item["slug"]),
                name=str(item.get("name") or item["slug"]),
                url=str(item["url"]),
                repo_path=str(item.get("repo_path") or ""),
                is_private=bool(item.get("is_private", False)),
                competitors=tuple(str(c) for c in (item.get("competitors") or [])),
                core_buyer=str(item.get("core_buyer") or ""),
            )
        )
    return out


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_finding_id(site_slug: str, discipline: str, route: str, fingerprint: str) -> str:
    raw = f"{site_slug}|{discipline.upper()}|{route.strip().lower()}|{fingerprint.strip().lower()}"
    return "CF-" + hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:10].upper()


SCHEMA_SQL = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS sites (
    slug TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    url TEXT NOT NULL,
    repo_path TEXT NOT NULL DEFAULT '',
    is_private INTEGER NOT NULL DEFAULT 0,
    last_git_sha TEXT NOT NULL DEFAULT '',
    last_baseline_utc TEXT NOT NULL DEFAULT '',
    total_routes INTEGER NOT NULL DEFAULT 0,
    audited_routes INTEGER NOT NULL DEFAULT 0,
    orphan_routes INTEGER NOT NULL DEFAULT 0,
    dead_end_routes INTEGER NOT NULL DEFAULT 0,
    deep_routes_ge4 INTEGER NOT NULL DEFAULT 0,
    total_lists INTEGER NOT NULL DEFAULT 0,
    healthy_lists INTEGER NOT NULL DEFAULT 0,
    total_controls INTEGER NOT NULL DEFAULT 0,
    explored_controls INTEGER NOT NULL DEFAULT 0,
    discovery_score INTEGER NOT NULL DEFAULT 100,
    ia_score INTEGER NOT NULL DEFAULT 100,
    ux_score INTEGER NOT NULL DEFAULT 100,
    trust_score INTEGER NOT NULL DEFAULT 100,
    speed_score INTEGER NOT NULL DEFAULT 100,
    tree_success_pct REAL NOT NULL DEFAULT 0.0,
    overall_perfection_score INTEGER NOT NULL DEFAULT 100
);

CREATE TABLE IF NOT EXISTS route_graph (
    site_slug TEXT NOT NULL,
    url TEXT NOT NULL,
    path TEXT NOT NULL,
    route_template TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'crawl',
    http_status INTEGER,
    click_depth INTEGER NOT NULL DEFAULT -1,
    in_degree INTEGER NOT NULL DEFAULT 0,
    out_degree INTEGER NOT NULL DEFAULT 0,
    is_orphan INTEGER NOT NULL DEFAULT 0,
    is_dead_end INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL DEFAULT '',
    last_crawled_utc TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (site_slug, url)
);

CREATE TABLE IF NOT EXISTS list_audits (
    site_slug TEXT NOT NULL,
    list_id TEXT NOT NULL,
    page_url TEXT NOT NULL,
    list_name TEXT NOT NULL,
    advertised_count INTEGER,
    rendered_count INTEGER NOT NULL DEFAULT 0,
    empty_flag INTEGER NOT NULL DEFAULT 0,
    count_mismatch_flag INTEGER NOT NULL DEFAULT 0,
    future_date_flag INTEGER NOT NULL DEFAULT 0,
    raw_dump_flag INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT '',
    last_audited_utc TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (site_slug, list_id)
);

CREATE TABLE IF NOT EXISTS element_coverage (
    site_slug TEXT NOT NULL,
    route_template TEXT NOT NULL,
    url TEXT NOT NULL,
    control_sig TEXT NOT NULL,
    label TEXT NOT NULL DEFAULT '',
    explored INTEGER NOT NULL DEFAULT 0,
    last_outcome TEXT NOT NULL DEFAULT '',
    last_audited_utc TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (site_slug, route_template, control_sig)
);

CREATE TABLE IF NOT EXISTS tree_tests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    site_slug TEXT NOT NULL,
    run_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_prompt TEXT NOT NULL,
    chosen_path TEXT NOT NULL DEFAULT '',
    success INTEGER NOT NULL DEFAULT 0,
    created_utc TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS findings (
    finding_id TEXT PRIMARY KEY,
    site_slug TEXT NOT NULL,
    partner TEXT NOT NULL,
    discipline TEXT NOT NULL,
    severity TEXT NOT NULL,
    potential INTEGER NOT NULL DEFAULT 5,
    importance INTEGER NOT NULL DEFAULT 5,
    ease INTEGER NOT NULL DEFAULT 5,
    pie_score REAL NOT NULL DEFAULT 5.0,
    fix_lane TEXT NOT NULL DEFAULT 'CEO_APPROVAL_REQUIRED',
    status TEXT NOT NULL DEFAULT 'OPEN',
    title TEXT NOT NULL,
    route TEXT NOT NULL DEFAULT '/',
    trail TEXT NOT NULL DEFAULT '',
    expected TEXT NOT NULL DEFAULT '',
    actual TEXT NOT NULL DEFAULT '',
    recommendation TEXT NOT NULL DEFAULT '',
    evidence_json TEXT NOT NULL DEFAULT '{}',
    first_seen_utc TEXT NOT NULL,
    last_seen_utc TEXT NOT NULL,
    verified_closed_utc TEXT NOT NULL DEFAULT '',
    reopen_count INTEGER NOT NULL DEFAULT 0,
    fixed_git_sha TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS restructure_proposals (
    proposal_id TEXT PRIMARY KEY,
    site_slug TEXT NOT NULL,
    partner TEXT NOT NULL,
    title TEXT NOT NULL,
    current_problem TEXT NOT NULL,
    proposed_shift TEXT NOT NULL,
    expected_impact TEXT NOT NULL,
    effort TEXT NOT NULL DEFAULT 'Medium',
    status TEXT NOT NULL DEFAULT 'PROPOSED',
    created_utc TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_runs (
    run_id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    started_utc TEXT NOT NULL,
    finished_utc TEXT NOT NULL DEFAULT '',
    sites_audited INTEGER NOT NULL DEFAULT 0,
    findings_opened INTEGER NOT NULL DEFAULT 0,
    findings_reopened INTEGER NOT NULL DEFAULT 0,
    findings_verified_closed INTEGER NOT NULL DEFAULT 0,
    notes TEXT NOT NULL DEFAULT ''
);
"""


class ConsultingLedger:
    """Persistent SQLite Case File enforcing closed-loop verification across agent runs."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or default_ledger_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def upsert_site(
        self,
        slug: str,
        name: str,
        url: str,
        *,
        repo_path: str = "",
        is_private: bool = False,
        git_sha: str = "",
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sites (slug, name, url, repo_path, is_private, last_git_sha)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    name=excluded.name,
                    url=excluded.url,
                    repo_path=excluded.repo_path,
                    is_private=excluded.is_private,
                    last_git_sha=CASE WHEN excluded.last_git_sha != '' THEN excluded.last_git_sha ELSE sites.last_git_sha END
                """,
                (slug, name, url, repo_path, int(is_private), git_sha),
            )

    def register_sites(self, sites: list[SiteTarget]) -> int:
        for s in sites:
            self.upsert_site(s.slug, s.name, s.url, repo_path=s.repo_path, is_private=s.is_private)
        return len(sites)

    def upsert_finding(
        self,
        *,
        site_slug: str,
        partner: str,
        discipline: str,
        severity: str,
        title: str,
        route: str = "/",
        fingerprint: str = "",
        potential: int = 7,
        importance: int = 7,
        ease: int = 7,
        fix_lane: str = "CEO_APPROVAL_REQUIRED",
        trail: str = "",
        expected: str = "",
        actual: str = "",
        recommendation: str = "",
        evidence: dict[str, Any] | None = None,
    ) -> tuple[str, str]:
        now = utc_now()
        fp = fingerprint or title
        fid = make_finding_id(site_slug, discipline, route, fp)
        pie = round((potential + importance + ease) / 3.0, 2)
        ev_json = json.dumps(evidence or {})

        with self._connect() as conn:
            row = conn.execute("SELECT status, reopen_count FROM findings WHERE finding_id = ?", (fid,)).fetchone()
            if row is None:
                conn.execute(
                    """
                    INSERT INTO findings (
                        finding_id, site_slug, partner, discipline, severity,
                        potential, importance, ease, pie_score, fix_lane, status,
                        title, route, trail, expected, actual, recommendation,
                        evidence_json, first_seen_utc, last_seen_utc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        fid,
                        site_slug,
                        partner,
                        discipline.upper(),
                        severity.upper(),
                        potential,
                        importance,
                        ease,
                        pie,
                        fix_lane,
                        title[:300],
                        route[:300],
                        trail[:400],
                        expected[:500],
                        actual[:500],
                        recommendation[:500],
                        ev_json,
                        now,
                        now,
                    ),
                )
                return fid, "opened"

            prev_status = str(row["status"])
            reopen_cnt = int(row["reopen_count"])
            if prev_status in ("VERIFIED_CLOSED", "FIXED_UNVERIFIED"):
                new_status = "REOPENED"
                reopen_cnt += 1
                event = "reopened"
            else:
                new_status = prev_status
                event = "refreshed"

            conn.execute(
                """
                UPDATE findings SET
                    partner=?, severity=?, potential=?, importance=?, ease=?, pie_score=?,
                    fix_lane=?, status=?, title=?, trail=?, expected=?, actual=?,
                    recommendation=?, evidence_json=?, last_seen_utc=?, reopen_count=?
                WHERE finding_id=?
                """,
                (
                    partner,
                    severity.upper(),
                    potential,
                    importance,
                    ease,
                    pie,
                    fix_lane,
                    new_status,
                    title[:300],
                    trail[:400],
                    expected[:500],
                    actual[:500],
                    recommendation[:500],
                    ev_json,
                    now,
                    reopen_cnt,
                    fid,
                ),
            )
            return fid, event

    def mark_fixed_unverified(self, finding_id: str, git_sha: str = "") -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "UPDATE findings SET status='FIXED_UNVERIFIED', fixed_git_sha=? WHERE finding_id=?",
                (git_sha, finding_id),
            )
            return cur.rowcount > 0

    def reconcile_retest_closures(
        self,
        site_slug: str,
        disciplines_checked: set[str],
        observed_finding_ids: set[str],
    ) -> tuple[int, int]:
        now = utc_now()
        closed = 0
        reopened = 0
        upper_discs = {d.upper() for d in disciplines_checked}
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT finding_id, discipline, status FROM findings WHERE site_slug = ? AND status IN ('FIXED_UNVERIFIED', 'REOPENED')",
                (site_slug,),
            ).fetchall()
            for r in rows:
                fid = str(r["finding_id"])
                disc = str(r["discipline"]).upper()
                if disc not in upper_discs:
                    continue
                if r["status"] == "FIXED_UNVERIFIED" and fid not in observed_finding_ids:
                    conn.execute(
                        "UPDATE findings SET status='VERIFIED_CLOSED', verified_closed_utc=? WHERE finding_id=?",
                        (now, fid),
                    )
                    closed += 1
                elif r["status"] == "REOPENED" and fid in observed_finding_ids:
                    reopened += 1
        return closed, reopened

    def upsert_restructure_proposal(
        self,
        *,
        site_slug: str,
        partner: str,
        title: str,
        current_problem: str,
        proposed_shift: str,
        expected_impact: str,
        effort: str = "Medium",
    ) -> str:
        pid = "RP-" + hashlib.sha1(f"{site_slug}|{title.lower()}".encode()).hexdigest()[:8].upper()
        now = utc_now()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO restructure_proposals (
                    proposal_id, site_slug, partner, title, current_problem,
                    proposed_shift, expected_impact, effort, status, created_utc
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'PROPOSED', ?)
                ON CONFLICT(proposal_id) DO UPDATE SET
                    current_problem=excluded.current_problem,
                    proposed_shift=excluded.proposed_shift,
                    expected_impact=excluded.expected_impact,
                    effort=excluded.effort
                """,
                (pid, site_slug, partner, title[:220], current_problem[:700], proposed_shift[:900], expected_impact[:500], effort, now),
            )
        return pid

    def recompute_site_scorecard(self, site_slug: str) -> dict[str, Any]:
        now = utc_now()
        with self._connect() as conn:
            site = conn.execute("SELECT * FROM sites WHERE slug = ?", (site_slug,)).fetchone()
            if not site:
                return {}
            is_priv = bool(site["is_private"])
            open_findings = conn.execute(
                "SELECT * FROM findings WHERE site_slug = ? AND status IN ('OPEN', 'REOPENED', 'DISPATCHED')",
                (site_slug,),
            ).fetchall()

            def _pillar_score(disciplines: set[str]) -> int:
                pen = 0
                for f in open_findings:
                    if str(f["discipline"]).upper() in disciplines:
                        pen += {"P0": 22, "P1": 11, "P2": 5, "P3": 2}.get(str(f["severity"]).upper(), 4)
                return max(0, 100 - pen)

            disc_score = 100 if is_priv else _pillar_score({"SEO_GEO", "DISTRIBUTION"})
            ia_score = _pillar_score({"IA_NESTING", "LIST_HYGIENE", "TREE_TEST"})
            ux_score = _pillar_score({"UX_JOURNEY", "CRO", "ONBOARDING", "SANDBOX", "DESIGN"})
            trust_score = _pillar_score({"TRUST_PROOF", "COPY_CLARITY", "COMPETITIVE"})
            speed_score = _pillar_score({"SPEED_MOBILE"})

            if is_priv:
                overall = round(0.30 * ia_score + 0.35 * ux_score + 0.15 * trust_score + 0.20 * speed_score)
            else:
                overall = round(
                    0.20 * disc_score
                    + 0.25 * ia_score
                    + 0.25 * ux_score
                    + 0.15 * trust_score
                    + 0.15 * speed_score
                )

            conn.execute(
                """
                UPDATE sites SET
                    last_baseline_utc=?, discovery_score=?, ia_score=?, ux_score=?,
                    trust_score=?, speed_score=?, overall_perfection_score=?
                WHERE slug=?
                """,
                (now, disc_score, ia_score, ux_score, trust_score, speed_score, overall, site_slug),
            )
            return dict(conn.execute("SELECT * FROM sites WHERE slug = ?", (site_slug,)).fetchone())

    def snapshot_all(self) -> dict[str, Any]:
        with self._connect() as conn:
            sites = [dict(r) for r in conn.execute("SELECT * FROM sites ORDER BY is_private ASC, name ASC").fetchall()]
            findings = [dict(r) for r in conn.execute("SELECT * FROM findings ORDER BY status ASC, pie_score DESC, last_seen_utc DESC").fetchall()]
            proposals = [dict(r) for r in conn.execute("SELECT * FROM restructure_proposals ORDER BY created_utc DESC").fetchall()]
            runs = [dict(r) for r in conn.execute("SELECT * FROM audit_runs ORDER BY started_utc DESC LIMIT 10").fetchall()]
            return {
                "generated_at": utc_now(),
                "sites": sites,
                "findings": findings,
                "proposals": proposals,
                "runs": runs,
            }
