#!/usr/bin/env python3
"""EN: Refresh the profile README activity block and metrics/metrics.svg.

  Standard library only. Reads public data through the GitHub GraphQL API
  with the token from GITHUB_TOKEN (the built-in Actions token is enough).
RU: Обновляет блок активности в README профиля и metrics/metrics.svg.

  Только стандартная библиотека. Читает публичные данные через GitHub GraphQL API
  с токеном из GITHUB_TOKEN (хватает встроенного токена Actions).
"""
import datetime as dt
import html
import json
import os
import pathlib
import re
import sys
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
SVG_OUT = ROOT / "metrics" / "metrics.svg"
LOGIN = os.environ.get("PROFILE_LOGIN", "play4cake")

# EN: Short labels for long repository names in the activity table.
# RU: Короткие подписи для длинных имён репозиториев в таблице активности.
SHORT = {
    "lgsm-killingfloor1-dedicated-achievements-whitelisted": "Killing Floor 1 server",
    "lgsm-rust-dedicated-steamdeck-verified-modded": "Rust server",
    "lgsm-valheim-dedicated-playfab-crossplay-vanila": "Valheim server",
    "lgsm-zombie-panic-source": "Zombie Panic! Source server",
    "steamhunters-friends-autoupdater": "SteamHunters autoupdater",
    "dns-resolver-checker": "DNS resolver checker",
    "container-notify": "Container notify",
    "image-keeper": "Image keeper",
    "github-notify": "GitHub notify",
    "desktop-hdd-stats": "Desktop HDD stats",
    "dozzle-agent-socket-proxy": "Dozzle agent socket proxy",
    "grafana-dashboards-voice-exporter": "Grafana voice exporter",
    "grafana-dashboards-valheim-exporter": "Grafana Valheim exporter",
    "mangohud-steamdeck-style": "MangoHud presets",
    "xfce-panels-gnome-style": "Xfce panels",
    "conky-skins": "Conky skins",
    "snapd-daily-cleaner": "snapd cleaner",
    "telegram-snap-webview-fix": "Telegram snap WebView fix",
    "elecard-deploy": "Elecard deploy",
    "valheim-interactive-map": "Valheim map",
    "valheim-server-builder": "Valheim builder",
    "amneziawg-dkms-el10": "AmneziaWG for EL10",
    "hw-error-notify": "HW error notify",
    "image-keeper-dockerd": "Image keeper (Docker)",
    "jobs-feed": "jobs-feed",
    "github-nx-notifications": "GitHub + Nextcloud notify",
    "telegram-visord-notify": "Telegram visord notify",
    "games-notify": "Games notify",
    "ak820-pro-tool": "AK820 Pro tool",
    "ventoy-black-theme": "Ventoy black theme",
}

QUERY = """
query($login: String!, $prs: String!, $merged: String!, $opened: String!, $mergedWeek: String!) {
  user(login: $login) {
    login name createdAt
    followers { totalCount }
    contributionsCollection {
      totalCommitContributions totalIssueContributions
      totalPullRequestContributions totalPullRequestReviewContributions
      contributionCalendar { totalContributions weeks { contributionDays { contributionCount date } } }
    }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100,
                 orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name url stargazerCount forkCount isArchived
        releases(first: 5, orderBy: {field: CREATED_AT, direction: DESC}) {
          totalCount nodes { name tagName url publishedAt isPrerelease }
        }
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
  }
  search(query: $prs, type: ISSUE, first: 6) {
    nodes { ... on PullRequest { title url number merged state createdAt repository { name } } }
  }
  merged: search(query: $merged, type: ISSUE, first: 1) { issueCount }
  opened: search(query: $opened, type: ISSUE, first: 1) { issueCount }
  mergedWeek: search(query: $mergedWeek, type: ISSUE, first: 1) { issueCount }
}
"""


# EN: Pull Shark achievement: merged pull requests, levels x1..x4.
# RU: Достижение Pull Shark: слитые pull request, уровни x1..x4.
PULL_SHARK = (2, 16, 128, 1024)


def graphql(token):
    week_ago = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=7)).strftime("%Y-%m-%d")
    body = json.dumps({"query": QUERY, "variables": {
        "login": LOGIN,
        "prs": f"author:{LOGIN} is:pr is:public sort:created-desc",
        "merged": f"author:{LOGIN} is:pr is:merged",
        "opened": f"author:{LOGIN} is:pr",
        "mergedWeek": f"author:{LOGIN} is:pr is:merged merged:>={week_ago}",
    }}).encode()
    req = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json",
        "User-Agent": "profile-metrics"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    if data.get("errors"):
        sys.exit("GraphQL error: " + json.dumps(data["errors"])[:500])
    return data["data"]


def esc(text):
    return html.escape(str(text), quote=True)


def short_date(iso):
    return dt.datetime.fromisoformat(iso.replace("Z", "+00:00")).strftime("%b %d, %Y")


# --- README activity block · блок активности в README ---

def activity_block(data):
    repos = data["user"]["repositories"]["nodes"]
    releases = []
    for repo in repos:
        for rel in repo["releases"]["nodes"]:
            if rel["publishedAt"]:
                releases.append((rel["publishedAt"], repo["name"], rel))
    releases.sort(reverse=True)

    rel_lines = []
    for published, repo, rel in releases[:5]:
        tag = esc(rel["tagName"]) + (" <sub>pre-release</sub>" if rel["isPrerelease"] else "")
        rel_lines.append(f'<li><a href="{esc(rel["url"])}">{esc(SHORT.get(repo, repo))} {tag}</a> · {short_date(published)}</li>')

    pr_lines = []
    for pr in data["search"]["nodes"]:
        if not pr:
            continue
        mark = "🟣" if pr["merged"] else ("🟢" if pr["state"] == "OPEN" else "⚪")
        pr_lines.append(f'<li>{mark} <a href="{esc(pr["url"])}">{esc(pr["title"])}</a> '
                        f'· {esc(SHORT.get(pr["repository"]["name"], pr["repository"]["name"]))} #{pr["number"]}</li>')

    empty = "<li>—</li>"
    return "\n".join([
        "<table>",
        "<tr>",
        '<th align="left">🚀 Latest releases · Последние релизы</th>',
        '<th align="left">🔀 Recent pull requests · Последние PR</th>',
        "</tr>",
        '<tr valign="top">',
        "<td>\n<ul>\n" + ("\n".join(rel_lines) or empty) + "\n</ul>\n</td>",
        "<td>\n<ul>\n" + ("\n".join(pr_lines) or empty) + "\n</ul>\n</td>",
        "</tr>",
        "</table>",
    ])


def update_readme(block):
    text = README.read_text(encoding="utf-8")
    start, end = "<!-- ACTIVITY:START -->", "<!-- ACTIVITY:END -->"
    if start not in text or end not in text:
        sys.exit("README markers not found")
    new = re.sub(re.escape(start) + ".*?" + re.escape(end),
                 lambda m: start + "\n" + block + "\n" + end, text, flags=re.S)
    README.write_text(new, encoding="utf-8")


# --- metrics SVG · SVG с показателями ---

BG, BORDER, TEXT, MUTED = "#0d1117", "#30363d", "#e6edf3", "#8b949e"
ACCENT, ACCENT2 = "#3fd0c9", "#5aa8ff"
LEVELS = ["#161b22", "#0e4a4f", "#13716f", "#27a39c", "#3fd0c9"]
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"


def years_since(iso):
    start = dt.datetime.fromisoformat(iso.replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    return now.year - start.year - ((now.month, now.day) < (start.month, start.day))


def stat_rows(x, y, title, rows):
    out = [f'<text x="{x}" y="{y}" class="h">{esc(title)}</text>']
    for i, (label, value) in enumerate(rows):
        yy = y + 30 + i * 26
        out.append(f'<circle cx="{x + 5}" cy="{yy - 5}" r="3.5" fill="{ACCENT if i % 2 == 0 else ACCENT2}"/>')
        out.append(f'<text x="{x + 18}" y="{yy}" class="t">{esc(label)}</text>')
        out.append(f'<text x="{x + 220}" y="{yy}" class="v" text-anchor="end">{esc(value)}</text>')
    return out


def calendar(x, y, weeks):
    days = [d for w in weeks for d in w["contributionDays"]]
    counts = sorted(d["contributionCount"] for d in days if d["contributionCount"] > 0)

    def level(c):
        if c <= 0 or not counts:
            return 0
        for i, q in enumerate((0.25, 0.5, 0.75), start=1):
            if c <= counts[int(q * (len(counts) - 1))]:
                return i
        return 4

    out = [f'<text x="{x}" y="{y}" class="h">Contributions · last 20 weeks</text>']
    for wi, week in enumerate(weeks[-20:]):
        for day in week["contributionDays"]:
            wd = dt.date.fromisoformat(day["date"]).isoweekday() % 7  # Sunday = 0 · воскресенье = 0
            out.append(f'<rect x="{x + wi * 14}" y="{y + 18 + wd * 14}" width="11" height="11" rx="2" '
                       f'fill="{LEVELS[level(day["contributionCount"])]}"><title>{esc(day["date"])}: '
                       f'{day["contributionCount"]}</title></rect>')
    return out


def languages(x, y, width, repos):
    sizes, colors = {}, {}
    for repo in repos:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
            colors[name] = edge["node"]["color"] or MUTED
    total = sum(sizes.values())
    out = [f'<text x="{x}" y="{y}" class="h">Languages · by code size</text>']
    if not total:
        return out
    top = sorted(sizes.items(), key=lambda kv: -kv[1])[:6]
    rest = total - sum(s for _, s in top)
    if rest > 0:
        top.append(("Other", rest))
        colors["Other"] = MUTED
    out.append(f'<clipPath id="bar"><rect x="{x}" y="{y + 14}" width="{width}" height="10" rx="5"/></clipPath>')
    out.append('<g clip-path="url(#bar)">')
    cur = x
    for name, size in top:
        w = width * size / total
        out.append(f'<rect x="{cur:.1f}" y="{y + 14}" width="{w + 0.5:.1f}" height="10" fill="{colors[name]}"/>')
        cur += w
    out.append("</g>")
    lx, ly = x, y + 46
    for name, size in top:
        label = f"{name} {100 * size / total:.1f}%"
        out.append(f'<circle cx="{lx + 5}" cy="{ly - 4}" r="5" fill="{colors[name]}"/>')
        out.append(f'<text x="{lx + 15}" y="{ly}" class="t">{esc(label)}</text>')
        lx += 22 + len(label) * 7.2
        if lx > x + width - 120:
            lx, ly = x, ly + 22
    return out


def pull_requests(y, width, data, days):
    """EN: Row with all-time pull request counts, the last 7 days and Pull Shark progress.
    RU: Строка с числом pull request за всё время, последними 7 днями и прогрессом Pull Shark.
    """
    merged, opened = data["merged"]["issueCount"], data["opened"]["issueCount"]
    week = sum(d["contributionCount"] for d in days[-7:])
    out = [f'<text x="30" y="{y}" class="h">Pull requests · all time</text>']
    cols = [("merged", merged), ("opened", opened), ("merged · 7 days", data["mergedWeek"]["issueCount"]),
            ("contributions · 7 days", week)]
    for i, (label, value) in enumerate(cols):
        x = 30 + i * 118
        out.append(f'<text x="{x}" y="{y + 34}" class="num">{esc(value)}</text>')
        out.append(f'<text x="{x}" y="{y + 54}" class="t">{esc(label)}</text>')

    got = sum(1 for t in PULL_SHARK if merged >= t)
    x, bar = 530, width - 560
    out.append(f'<text x="{x}" y="{y}" class="h">Achievement · Pull Shark</text>')
    if got == len(PULL_SHARK):
        out.append(f'<text x="{x}" y="{y + 30}" class="v">x{got} · top level reached</text>')
        frac, note = 1.0, f"{merged} merged pull requests"
    else:
        goal = PULL_SHARK[got]
        level = f"x{got} → x{got + 1}" if got else "next: x1"
        out.append(f'<text x="{x}" y="{y + 30}" class="v">{esc(level)}</text>')
        out.append(f'<text x="{x + bar}" y="{y + 30}" class="v" text-anchor="end">{merged} / {goal}</text>')
        frac, note = merged / goal, f"{goal - merged} more merged pull requests to x{got + 1}"
    out.append(f'<defs><linearGradient id="shark" x1="0" x2="1"><stop offset="0" stop-color="{ACCENT}"/>'
               f'<stop offset="1" stop-color="{ACCENT2}"/></linearGradient></defs>')
    out.append(f'<rect x="{x}" y="{y + 40}" width="{bar}" height="10" rx="5" fill="{LEVELS[0]}" stroke="{BORDER}"/>')
    if frac > 0:
        out.append(f'<rect x="{x}" y="{y + 40}" width="{max(10, bar * min(frac, 1)):.1f}" height="10" rx="5" fill="url(#shark)"/>')
    out.append(f'<text x="{x}" y="{y + 68}" class="t">{esc(note)}</text>')
    return out


def build_svg(data):
    user = data["user"]
    cc = user["contributionsCollection"]
    repos = [r for r in user["repositories"]["nodes"] if not r["isArchived"]]
    stars = sum(r["stargazerCount"] for r in repos)
    forks = sum(r["forkCount"] for r in repos)
    rels = sum(r["releases"]["totalCount"] for r in repos)
    years = years_since(user["createdAt"])
    joined = f"Joined GitHub {years} year{'s' if years != 1 else ''} ago"

    width, height = 840, 420
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f"<style>text{{font-family:{FONT};fill:{TEXT}}}"
        f".h{{font-size:14px;font-weight:600;fill:{ACCENT}}}"
        f".t{{font-size:13px;fill:{MUTED}}}.v{{font-size:13px;font-weight:600}}"
        f".big{{font-size:22px;font-weight:700}}.num{{font-size:20px;font-weight:700}}.sub{{font-size:13px;fill:{MUTED}}}</style>",
        f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="10" fill="{BG}" stroke="{BORDER}"/>',
        f'<text x="30" y="44" class="big">{esc(user["login"])}</text>',
        f'<text x="30" y="66" class="sub">{esc(user["name"] or "")} · {esc(joined)} · '
        f'{cc["contributionCalendar"]["totalContributions"]} contributions in the last year</text>',
        f'<line x1="30" y1="84" x2="{width - 30}" y2="84" stroke="{BORDER}"/>',
    ]
    parts += stat_rows(30, 112, "Activity · last 12 months", [
        ("Commits", cc["totalCommitContributions"]),
        ("Pull requests opened", cc["totalPullRequestContributions"]),
        ("Issues opened", cc["totalIssueContributions"]),
        ("Pull requests reviewed", cc["totalPullRequestReviewContributions"]),
    ])
    parts += stat_rows(280, 112, "Repositories", [
        ("Public repositories", user["repositories"]["totalCount"]),
        ("Stars received", stars),
        ("Releases", rels),
        ("Followers", user["followers"]["totalCount"]),
    ])
    parts += calendar(530, 112, cc["contributionCalendar"]["weeks"])
    days = [d for w in cc["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    parts += pull_requests(262, width, data, days)
    parts += languages(30, 352, width - 60, repos)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    data = graphql(token)
    update_readme(activity_block(data))
    SVG_OUT.parent.mkdir(exist_ok=True)
    SVG_OUT.write_text(build_svg(data), encoding="utf-8")
    print("README and metrics updated")


if __name__ == "__main__":
    main()
