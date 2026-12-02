"""Draw assets/stats.svg from the GitHub API.

Run by .github/workflows/stats.yml with the workflow's own GITHUB_TOKEN.
Run locally without one and it asks the GitHub CLI (`gh api graphql`).
"""

import json
import os
import subprocess
import sys
import urllib.request
from datetime import datetime, timedelta, timezone
from html import escape

LOGIN = "luraselenehalo"
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "stats.svg")


def graphql(query, variables=None):
    variables = variables or {}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            data=json.dumps({"query": query, "variables": variables}).encode(),
            headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            body = json.load(r)
    else:
        args = ["gh", "api", "graphql", "-f", f"query={query}"]
        for k, v in variables.items():
            args += ["-F", f"{k}={v}"]
        body = json.loads(subprocess.run(args, capture_output=True, check=True, text=True).stdout)
    if body.get("errors"):
        sys.exit(f"GitHub API: {body['errors']}")
    return body["data"]


def stats():
    now = datetime.now(timezone.utc).replace(microsecond=0)
    year_ago = now - timedelta(days=365)
    d = graphql(
        """query($login: String!, $from: DateTime!, $to: DateTime!) {
          user(login: $login) {
            pullRequests { totalCount }
            issues { totalCount }
            repositories(ownerAffiliations: OWNER, first: 100, isFork: false) {
              nodes { stargazerCount }
            }
            contributionsCollection { contributionYears }
            lastYear: contributionsCollection(from: $from, to: $to) {
              commitContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
              pullRequestContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
              issueContributionsByRepository(maxRepositories: 100) { repository { nameWithOwner } }
            }
          }
        }""",
        {"login": LOGIN, "from": year_ago.isoformat(), "to": now.isoformat()},
    )["user"]

    commits = 0
    for year in d["contributionsCollection"]["contributionYears"]:
        start = datetime(year, 1, 1, tzinfo=timezone.utc)
        end = min(datetime(year, 12, 31, 23, 59, 59, tzinfo=timezone.utc), now)
        y = graphql(
            """query($login: String!, $from: DateTime!, $to: DateTime!) {
              user(login: $login) { contributionsCollection(from: $from, to: $to) {
                totalCommitContributions restrictedContributionsCount } }
            }""",
            {"login": LOGIN, "from": start.isoformat(), "to": end.isoformat()},
        )["user"]["contributionsCollection"]
        commits += y["totalCommitContributions"]

    last = d["lastYear"]
    repos = {
        c["repository"]["nameWithOwner"]
        for key in (
            "commitContributionsByRepository",
            "pullRequestContributionsByRepository",
            "issueContributionsByRepository",
        )
        for c in last[key]
    }
    return [
        ("star", "Total Stars Earned", sum(n["stargazerCount"] for n in d["repositories"]["nodes"])),
        ("commit", "Total Commits", commits),
        ("pr", "Total PRs", d["pullRequests"]["totalCount"]),
        ("issue", "Total Issues", d["issues"]["totalCount"]),
        ("repo", "Contributed to (last year)", len(repos)),
    ]


# 16x16 outline icons, drawn with the icon colour.
ICONS = {
    "star": '<path d="M8 1.6l1.9 4 4.4.5-3.3 3 .9 4.3L8 11.2l-3.9 2.2.9-4.3-3.3-3 4.4-.5z"/>',
    "commit": '<circle cx="8" cy="8" r="2.6"/><path d="M1 8h4.4M10.6 8H15"/>',
    "pr": '<circle cx="4" cy="3.5" r="1.8"/><circle cx="4" cy="12.5" r="1.8"/><circle cx="12" cy="12.5" r="1.8"/>'
    '<path d="M4 5.3v5.4M12 10.7V6.5a2 2 0 0 0-2-2H7.5M9 3l-1.5 1.5L9 6"/>',
    "issue": '<circle cx="8" cy="8" r="6.3"/><path d="M8 4.6v4"/><circle cx="8" cy="11.2" r=".6"/>',
    "repo": '<path d="M3 2.5h8.5a1 1 0 0 1 1 1v9H4a1 1 0 0 0-1 1zM3 13.5a1 1 0 0 0 1 1h8.5v-2"/>',
}


def svg(rows):
    out = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="495" height="195" viewBox="0 0 495 195" '
        'role="img" aria-label="Lura Dev\'s GitHub stats">',
        "<style>"
        ".t{font:600 18px 'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif;fill:#c4b5fd}"
        ".l{font:600 14px 'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif;fill:#e2e8f0}"
        ".v{font:700 14px 'Segoe UI',Ubuntu,'Helvetica Neue',sans-serif;fill:#f5f3ff}"
        ".i{fill:none;stroke:#fde68a;stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}"
        "</style>",
        '<defs><radialGradient id="glow"><stop offset="0" stop-color="#fde68a" stop-opacity=".35"/>'
        '<stop offset="1" stop-color="#fde68a" stop-opacity="0"/></radialGradient>'
        '<mask id="crescent"><rect width="495" height="195" fill="#fff"/>'
        '<circle cx="418" cy="92" r="34" fill="#000"/></mask></defs>',
        '<rect x=".5" y=".5" width="494" height="194" rx="10" fill="#0b1026" stroke="#262c55"/>',
    ]
    for x, y, r in ((330, 30, 1), (470, 40, 1.2), (350, 160, .8), (455, 170, 1), (300, 120, .7), (470, 120, .8)):
        out.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#e2e8f0" opacity=".7"/>')
    out += [
        '<circle cx="400" cy="100" r="62" fill="url(#glow)"/>',
        '<circle cx="400" cy="100" r="40" fill="#fde68a" mask="url(#crescent)"/>',
        '<text x="25" y="38" class="t">Lura Dev\'s GitHub stats</text>',
    ]
    for n, (icon, label, value) in enumerate(rows):
        y = 70 + n * 25
        out.append(f'<g class="i" transform="translate(25 {y - 12})">{ICONS[icon]}</g>')
        out.append(f'<text x="50" y="{y}" class="l">{escape(label)}:</text>')
        out.append(f'<text x="245" y="{y}" class="v">{value:,}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    rows = stats()
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg(rows))
    for _, label, value in rows:
        print(f"{label}: {value}")
