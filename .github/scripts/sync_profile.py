#!/usr/bin/env python3
"""
Fetches live LeetCode stats (without exposing raw random username on the card)
and live GitHub profile/repository metrics, then renders mobile-friendly animated
dark/light SVG cards for Arpita's GitHub profile README.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import math
import os
import urllib.error
import urllib.request
from pathlib import Path

GITHUB_USER = os.environ.get("GITHUB_USER", "arpitaX166")
LEETCODE_USER = os.environ.get("LEETCODE_USER", "xEiKdnCe1N")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = Path(os.environ.get("OUT_DIR", "assets"))

LEETCODE_QUERY = """
query getUserProfile($username: String!) {
  allQuestionsCount {
    difficulty
    count
  }
  matchedUser(username: $username) {
    submitStatsGlobal {
      acSubmissionNum {
        difficulty
        count
      }
    }
    profile {
      ranking
      reputation
    }
    userCalendar {
      streak
      totalActiveDays
    }
  }
  recentAcSubmissionList(username: $username, limit: 3) {
    title
    lang
    timestamp
  }
}
"""


def fetch_json(url: str, payload: dict | None = None, headers: dict | None = None) -> dict:
    req_headers = {"User-Agent": "arpitaX166-profile-sync/1.0"}
    if headers:
        req_headers.update(headers)
    data = None
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=req_headers, method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def get_leetcode_data() -> dict:
    fallback = {
        "total_solved": 0,
        "total_questions": 3500,
        "easy_solved": 0,
        "easy_total": 850,
        "medium_solved": 0,
        "medium_total": 1800,
        "hard_solved": 0,
        "hard_total": 850,
        "streak": 0,
        "active_days": 0,
        "ranking": None,
        "recent": [],
        "ok": False,
    }
    try:
        res = fetch_json(
            "https://leetcode.com/graphql",
            payload={"query": LEETCODE_QUERY, "variables": {"username": LEETCODE_USER}},
            headers={"Referer": "https://leetcode.com"},
        )
        data = res.get("data") or {}
        all_q = {item["difficulty"]: item["count"] for item in (data.get("allQuestionsCount") or [])}
        user = data.get("matchedUser") or {}
        ac_list = (user.get("submitStatsGlobal") or {}).get("acSubmissionNum") or []
        ac = {item["difficulty"]: item["count"] for item in ac_list}
        cal = user.get("userCalendar") or {}
        ranking = (user.get("profile") or {}).get("ranking")
        if ranking and ranking >= 5_000_000:
            ranking = None
        recent = data.get("recentAcSubmissionList") or []
        return {
            "total_solved": ac.get("All", 0),
            "total_questions": max(all_q.get("All", 1), 1),
            "easy_solved": ac.get("Easy", 0),
            "easy_total": max(all_q.get("Easy", 1), 1),
            "medium_solved": ac.get("Medium", 0),
            "medium_total": max(all_q.get("Medium", 1), 1),
            "hard_solved": ac.get("Hard", 0),
            "hard_total": max(all_q.get("Hard", 1), 1),
            "streak": cal.get("streak", 0) or 0,
            "active_days": cal.get("totalActiveDays", 0) or 0,
            "ranking": ranking,
            "recent": recent,
            "ok": True,
        }
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"Warning: LeetCode fetch failed ({exc}); using fallback.")
        return fallback


def get_github_data() -> dict:
    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    try:
        user = fetch_json(f"https://api.github.com/users/{GITHUB_USER}", headers=headers)
        repos = fetch_json(
            f"https://api.github.com/users/{GITHUB_USER}/repos?sort=pushed&per_page=10",
            headers=headers,
        )
        non_profile_repos = [r for r in repos if r.get("name", "").lower() != GITHUB_USER.lower()]
        latest_repo = non_profile_repos[0]["name"] if non_profile_repos else GITHUB_USER
        languages = []
        for r in non_profile_repos:
            lang = r.get("language")
            if lang and lang not in languages:
                languages.append(lang)
        return {
            "public_repos": user.get("public_repos", len(repos)),
            "followers": user.get("followers", 0),
            "latest_repo": latest_repo,
            "top_languages": languages[:4] or ["Java", "Shell", "MDX"],
            "ok": True,
        }
    except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
        print(f"Warning: GitHub fetch failed ({exc}); using fallback.")
        return {
            "public_repos": 5,
            "followers": 0,
            "latest_repo": "docs",
            "top_languages": ["MDX", "Shell", "Java"],
            "ok": False,
        }


def render_leetcode_svg(lc: dict, synced_at: str, dark: bool) -> str:
    """Mobile-first compact 520x270 card with large crisp fonts and zero raw handle."""
    if dark:
        bg1, bg2 = "#0d1117", "#141b2d"
        border = "#1e293b"
        text_primary = "#f1f5f9"
        text_muted = "#94a3b8"
        track = "#1e293b"
        pill_bg = "#131c31"
        accent = "#38bdf8"
        accent2 = "#a78bfa"
        easy_c, med_c, hard_c = "#34d399", "#fbbf24", "#f87171"
        live_c = "#34d399"
    else:
        bg1, bg2 = "#ffffff", "#f1f5f9"
        border = "#cbd5e1"
        text_primary = "#0f172a"
        text_muted = "#475569"
        track = "#e2e8f0"
        pill_bg = "#eef2ff"
        accent = "#0284c7"
        accent2 = "#7c3aed"
        easy_c, med_c, hard_c = "#059669", "#d97706", "#dc2626"
        live_c = "#059669"

    r = 46
    circ = 2 * math.pi * r
    pct = min(lc["total_solved"] / lc["total_questions"], 1.0)
    vis_pct = pct if lc["total_solved"] > 0 else 0.04
    dash_target = circ * (1 - vis_pct)

    bar_w = 304
    e_w = max(6 if lc["easy_solved"] > 0 else 0, round(bar_w * min(lc["easy_solved"] / lc["easy_total"], 1.0)))
    m_w = max(6 if lc["medium_solved"] > 0 else 0, round(bar_w * min(lc["medium_solved"] / lc["medium_total"], 1.0)))
    h_w = max(6 if lc["hard_solved"] > 0 else 0, round(bar_w * min(lc["hard_solved"] / lc["hard_total"], 1.0)))

    if lc["recent"]:
        latest = lc["recent"][0]
        raw_title = latest.get("title", "")
        if len(raw_title) > 28:
            raw_title = raw_title[:25] + "..."
        lang = latest.get("lang", "")
        footer_text = f"Latest AC: {raw_title}" + (f" ({lang})" if lang else "")
    else:
        footer_text = "Auto-synced every 6h"

    rank_str = f"#{lc['ranking']:,}" if lc["ranking"] else "Starting"
    pct_label = f"{pct * 100:.1f}%" if lc["total_solved"] > 0 else "LIVE"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 274" width="520" height="274" role="img" aria-label="Arpita Pandey LeetCode Progress">
  <defs>
    <linearGradient id="lcBg" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <linearGradient id="lcRing" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="{accent}"/>
      <stop offset="100%" stop-color="{accent2}"/>
    </linearGradient>
    <style>
      .sans {{ font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; }}
      .mono {{ font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
      .ring-anim {{
        stroke-dasharray: {circ:.2f};
        stroke-dashoffset: {circ:.2f};
        animation: fillRing 1.4s ease-out forwards;
      }}
      .bar-anim-e {{ animation: growE 1.0s ease-out forwards; }}
      .bar-anim-m {{ animation: growM 1.2s ease-out forwards; }}
      .bar-anim-h {{ animation: growH 1.4s ease-out forwards; }}
      .live-dot {{ animation: pulse 2s ease-in-out infinite; }}
      @keyframes fillRing {{ to {{ stroke-dashoffset: {dash_target:.2f}; }} }}
      @keyframes growE {{ from {{ width: 0; }} to {{ width: {e_w}; }} }}
      @keyframes growM {{ from {{ width: 0; }} to {{ width: {m_w}; }} }}
      @keyframes growH {{ from {{ width: 0; }} to {{ width: {h_w}; }} }}
      @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.35; }} }}
    </style>
  </defs>

  <rect x="0.75" y="0.75" width="518.5" height="272.5" rx="16" fill="url(#lcBg)" stroke="{border}" stroke-width="1.5"/>
  <rect x="0" y="0" width="520" height="3.5" rx="1.75" fill="url(#lcRing)"/>

  <!-- Header (NO raw random LeetCode handle displayed) -->
  <text x="24" y="38" class="sans" font-size="19" font-weight="700" fill="{text_primary}">LeetCode Progress</text>
  <rect x="404" y="18" width="92" height="28" rx="14" fill="{pill_bg}" stroke="{border}" stroke-width="1"/>
  <circle class="live-dot" cx="422" cy="32" r="4.5" fill="{live_c}"/>
  <text x="434" y="36.5" class="mono" font-size="11.5" font-weight="600" fill="{text_primary}">SYNCED</text>

  <!-- Left: Animated Radial Ring -->
  <g transform="translate(88, 122)">
    <circle cx="0" cy="0" r="{r}" fill="none" stroke="{track}" stroke-width="10"/>
    <circle class="ring-anim" cx="0" cy="0" r="{r}" fill="none" stroke="url(#lcRing)" stroke-width="10" stroke-linecap="round" transform="rotate(-90)"/>
    <text x="0" y="5" text-anchor="middle" class="sans" font-size="29" font-weight="800" fill="{text_primary}">{lc['total_solved']}</text>
    <text x="0" y="24" text-anchor="middle" class="mono" font-size="11" font-weight="600" fill="{text_muted}">SOLVED · {pct_label}</text>
  </g>

  <!-- Right: Spacious Difficulty Bars -->
  <g transform="translate(190, 74)">
    <text x="0" y="13" class="sans" font-size="14" font-weight="700" fill="{easy_c}">Easy</text>
    <text x="{bar_w}" y="13" text-anchor="end" class="mono" font-size="13" fill="{text_muted}">{lc['easy_solved']} / {lc['easy_total']}</text>
    <rect x="0" y="22" width="{bar_w}" height="9" rx="4.5" fill="{track}"/>
    <rect class="bar-anim-e" x="0" y="22" width="{e_w}" height="9" rx="4.5" fill="{easy_c}"/>

    <text x="0" y="54" class="sans" font-size="14" font-weight="700" fill="{med_c}">Medium</text>
    <text x="{bar_w}" y="54" text-anchor="end" class="mono" font-size="13" fill="{text_muted}">{lc['medium_solved']} / {lc['medium_total']}</text>
    <rect x="0" y="63" width="{bar_w}" height="9" rx="4.5" fill="{track}"/>
    <rect class="bar-anim-m" x="0" y="63" width="{m_w}" height="9" rx="4.5" fill="{med_c}"/>

    <text x="0" y="95" class="sans" font-size="14" font-weight="700" fill="{hard_c}">Hard</text>
    <text x="{bar_w}" y="95" text-anchor="end" class="mono" font-size="13" fill="{text_muted}">{lc['hard_solved']} / {lc['hard_total']}</text>
    <rect x="0" y="104" width="{bar_w}" height="9" rx="4.5" fill="{track}"/>
    <rect class="bar-anim-h" x="0" y="104" width="{h_w}" height="9" rx="4.5" fill="{hard_c}"/>
  </g>

  <!-- Horizontal KPI Row (big & readable on mobile) -->
  <g transform="translate(24, 198)">
    <rect x="0" y="0" width="148" height="36" rx="9" fill="{pill_bg}" stroke="{border}" stroke-width="1"/>
    <text x="12" y="23" class="sans" font-size="12.5" fill="{text_muted}">Streak</text>
    <text x="136" y="23" text-anchor="end" class="mono" font-size="13.5" font-weight="700" fill="{text_primary}">{lc['streak']}d</text>

    <rect x="162" y="0" width="148" height="36" rx="9" fill="{pill_bg}" stroke="{border}" stroke-width="1"/>
    <text x="174" y="23" class="sans" font-size="12.5" fill="{text_muted}">Active</text>
    <text x="298" y="23" text-anchor="end" class="mono" font-size="13.5" font-weight="700" fill="{text_primary}">{lc['active_days']}d</text>

    <rect x="324" y="0" width="148" height="36" rx="9" fill="{pill_bg}" stroke="{border}" stroke-width="1"/>
    <text x="336" y="23" class="sans" font-size="12.5" fill="{text_muted}">Rank</text>
    <text x="460" y="23" text-anchor="end" class="mono" font-size="12.5" font-weight="700" fill="{accent}">{html.escape(rank_str)}</text>
  </g>

  <!-- Footer -->
  <text x="24" y="257" class="mono" font-size="11.5" fill="{text_muted}">{html.escape(footer_text)}</text>
  <text x="496" y="257" text-anchor="end" class="mono" font-size="11" fill="{text_muted}">{html.escape(synced_at)}</text>
</svg>
"""


def render_sde_terminal_svg(gh: dict, lc: dict, synced_at: str, dark: bool) -> str:
    """Mobile-first compact 540x286 terminal card with larger crisp monospace text."""
    if dark:
        bg = "#0d1117"
        header_bg = "#161b22"
        border = "#1e293b"
        text = "#e2e8f0"
        muted = "#94a3b8"
        key_c = "#38bdf8"
        str_c = "#34d399"
        num_c = "#a78bfa"
        prompt_c = "#f472b6"
        bar_c = "#38bdf8"
    else:
        bg = "#ffffff"
        header_bg = "#f1f5f9"
        border = "#cbd5e1"
        text = "#0f172a"
        muted = "#475569"
        key_c = "#0284c7"
        str_c = "#059669"
        num_c = "#7c3aed"
        prompt_c = "#db2777"
        bar_c = "#0284c7"

    langs = ", ".join(f'"{html.escape(l)}"' for l in gh["top_languages"][:3])
    latest_repo = html.escape(gh["latest_repo"])

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 540 286" width="540" height="286" role="img" aria-label="Dynamic SDE Live Snapshot">
  <defs>
    <clipPath id="termClip">
      <rect width="540" height="286" rx="14"/>
    </clipPath>
    <style>
      .mono {{ font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
      .blink {{ animation: cur 1.05s steps(2, start) infinite; }}
      .fade-1 {{ opacity: 0; animation: fadeIn 0.5s ease 0.1s forwards; }}
      .fade-2 {{ opacity: 0; animation: fadeIn 0.5s ease 0.35s forwards; }}
      .fade-3 {{ opacity: 0; animation: fadeIn 0.5s ease 0.6s forwards; }}
      .fade-4 {{ opacity: 0; animation: fadeIn 0.5s ease 0.85s forwards; }}
      .fade-5 {{ opacity: 0; animation: fadeIn 0.5s ease 1.1s forwards; }}
      .live-dot {{ animation: pulse 2s ease-in-out infinite; }}
      @keyframes cur {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0; }} }}
      @keyframes fadeIn {{ to {{ opacity: 1; }} }}
      @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.3; }} }}
    </style>
  </defs>

  <g clip-path="url(#termClip)">
    <rect width="540" height="286" rx="14" fill="{bg}" stroke="{border}" stroke-width="1.5"/>
    <rect width="540" height="40" fill="{header_bg}"/>
    <line x1="0" y1="40" x2="540" y2="40" stroke="{border}" stroke-width="1"/>

    <circle cx="22" cy="20" r="6" fill="#f87171"/>
    <circle cx="42" cy="20" r="6" fill="#fbbf24"/>
    <circle cx="62" cy="20" r="6" fill="#34d399"/>
    <text x="270" y="25" text-anchor="middle" class="mono" font-size="13" fill="{muted}">sde-status --live</text>

    <circle class="live-dot" cx="464" cy="20" r="4.5" fill="#34d399"/>
    <text x="476" y="24.5" class="mono" font-size="11.5" font-weight="600" fill="{muted}">SYNCED</text>

    <text x="22" y="70" class="mono" font-size="14" fill="{prompt_c}">$<tspan fill="{text}"> whoami --sde</tspan></text>

    <g class="fade-1">
      <text x="22" y="96" class="mono" font-size="14" fill="{muted}">{{</text>
      <text x="40" y="120" class="mono" font-size="14" fill="{key_c}">"name"<tspan fill="{muted}">: </tspan><tspan fill="{str_c}">"Arpita Pandey"</tspan><tspan fill="{muted}">,</tspan></text>
    </g>

    <g class="fade-2">
      <text x="40" y="144" class="mono" font-size="14" fill="{key_c}">"intern"<tspan fill="{muted}">: </tspan><tspan fill="{str_c}">"Negentro AI (Research)"</tspan><tspan fill="{muted}">,</tspan></text>
      <text x="40" y="168" class="mono" font-size="14" fill="{key_c}">"stack"<tspan fill="{muted}">: </tspan><tspan fill="{muted}">[</tspan><tspan fill="{str_c}">"Java","Python","React","Node"</tspan><tspan fill="{muted}">],</tspan></text>
    </g>

    <g class="fade-3">
      <text x="40" y="192" class="mono" font-size="14" fill="{key_c}">"repos"<tspan fill="{muted}">: </tspan><tspan fill="{num_c}">{gh['public_repos']}</tspan><tspan fill="{muted}">,  </tspan><tspan fill="{key_c}">"leetcode"</tspan><tspan fill="{muted}">: </tspan><tspan fill="{num_c}">{lc['total_solved']}</tspan><tspan fill="{muted}">,</tspan></text>
      <text x="40" y="216" class="mono" font-size="14" fill="{key_c}">"latest_repo"<tspan fill="{muted}">: </tspan><tspan fill="{str_c}">"{latest_repo}"</tspan><tspan fill="{muted}">,</tspan></text>
    </g>

    <g class="fade-4">
      <text x="40" y="240" class="mono" font-size="14" fill="{key_c}">"langs"<tspan fill="{muted}">: </tspan><tspan fill="{muted}">[</tspan><tspan fill="{str_c}">{langs}</tspan><tspan fill="{muted}">]</tspan></text>
    </g>

    <g class="fade-5">
      <text x="22" y="268" class="mono" font-size="13" fill="{muted}">}}  <tspan fill="{bar_c}">#</tspan> {html.escape(synced_at)}<tspan class="blink" fill="{bar_c}"> ▋</tspan></text>
    </g>
  </g>
</svg>
"""


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    synced_at = dt.datetime.now(dt.timezone.utc).strftime("%d %b %Y · %H:%M UTC")
    lc = get_leetcode_data()
    gh = get_github_data()

    (OUT_DIR / "leetcode-dark.svg").write_text(render_leetcode_svg(lc, synced_at, dark=True), encoding="utf-8")
    (OUT_DIR / "leetcode-light.svg").write_text(render_leetcode_svg(lc, synced_at, dark=False), encoding="utf-8")
    (OUT_DIR / "sde-terminal-dark.svg").write_text(render_sde_terminal_svg(gh, lc, synced_at, dark=True), encoding="utf-8")
    (OUT_DIR / "sde-terminal-light.svg").write_text(render_sde_terminal_svg(gh, lc, synced_at, dark=False), encoding="utf-8")

    snapshot = {
        "leetcode": {k: v for k, v in lc.items() if k != "recent"},
        "leetcode_recent_count": len(lc["recent"]),
        "github": gh,
    }
    (OUT_DIR / "stats-snapshot.json").write_text(json.dumps(snapshot, indent=2) + "\n", encoding="utf-8")
    print(f"Updated SVGs in {OUT_DIR} — LeetCode solved: {lc['total_solved']}, GitHub repos: {gh['public_repos']}")


if __name__ == "__main__":
    main()
