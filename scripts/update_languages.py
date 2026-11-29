"""Rebuild the auto-updated blocks (language table, repo list) in README.md from the public repos of the profile owner.

Runs in GitHub Actions (see .github/workflows/update-readme.yml). Counts bytes of code per
language across public, non-fork repos and rewrites the block between the LANGS markers.
"""
import json, os, re, sys, urllib.request

USER = os.environ.get("PROFILE_USER", "NumberFive-immune")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
# Markup/docs are not programming work; leave them out so the chart reflects code.
EXCLUDE = {"HTML", "CSS", "SCSS", "Jupyter Notebook", "Dockerfile", "Makefile", "Batchfile"}
TOP = 6
BAR = 20


def api(path):
    req = urllib.request.Request(
        "https://api.github.com" + path,
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-bot"}
        | ({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {}),
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    totals = {}
    listed = []
    page = 1
    while True:
        repos = api(f"/users/{USER}/repos?per_page=100&page={page}&type=owner")
        if not repos:
            break
        for r in repos:
            if r["fork"] or r["name"].lower() == USER.lower():
                continue
            if (r["description"] and not r["archived"]
                    and not r["name"].lower().endswith(".github.io")):
                listed.append(r)
            for lang, n in api(f"/repos/{USER}/{r['name']}/languages").items():
                if lang not in EXCLUDE:
                    totals[lang] = totals.get(lang, 0) + n
        page += 1
    total = sum(totals.values()) or 1
    rows = sorted(totals.items(), key=lambda kv: -kv[1])[:TOP]
    lines = ["| Language | Share of code in my public repos |", "|---|---|"]
    for lang, n in rows:
        pct = 100 * n / total
        filled = max(1, round(pct / 100 * BAR)) if pct > 0 else 0
        lines.append(f"| **{lang}** | `{'█' * filled}{'░' * (BAR - filled)}` {pct:.1f}% |")
    block = "\n".join(lines)

    listed.sort(key=lambda r: r["pushed_at"], reverse=True)
    plines = ["| Repository | What it is | Main language |", "|---|---|---|"]
    for r in listed[:10]:
        plines.append(f"| [**{r['name']}**]({r['html_url']}) | {r['description'].replace('|', '/')} | {r['language'] or '-'} |")
    pblock = "\n".join(plines)

    path = "README.md"
    s = open(path, encoding="utf-8").read()
    new = s
    for tag, text in (("LANGS", block), ("PROJECTS", pblock)):
        new = re.sub(
            rf"(<!--{tag}:START-->).*?(<!--{tag}:END-->)",
            lambda m, t=text: f"{m.group(1)}\n{t}\n{m.group(2)}",
            new, flags=re.S,
        )
    if new != s:
        open(path, "w", encoding="utf-8").write(new)
        print("README updated")
    else:
        print("No change")


if __name__ == "__main__":
    sys.exit(main())
