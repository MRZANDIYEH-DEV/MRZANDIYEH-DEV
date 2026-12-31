import json
import os
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "MRZANDIYEH-DEV")
TOKEN = os.environ.get("GITHUB_TOKEN")
ROOT = Path(__file__).resolve().parents[1]
SVG_PATHS = [
    ROOT / "assets" / "Dark" / "github-statistics-dark.svg",
    ROOT / "assets" / "Light" / "github-statistics-light.svg",
]

def github_request(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "MRZANDIYEH-DEV-profile-stats", "X-GitHub-Api-Version": "2022-11-28"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))

def get_repositories():
    repositories, page = [], 1
    while True:
        data = github_request(f"https://api.github.com/users/{USERNAME}/repos?type=owner&per_page=100&page={page}")
        if not data:
            break
        repositories.extend(data)
        page += 1
    return repositories

def get_contributions():
    query = "query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar { totalContributions } } } }"
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    headers = {"Accept": "application/vnd.github+json", "Content-Type": "application/json", "User-Agent": "MRZANDIYEH-DEV-profile-stats"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    request = urllib.request.Request("https://api.github.com/graphql", data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
        return result["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    except Exception as error:
        print(f"Could not fetch contributions: {error}")
        return "--"

def replace_stat(svg, label, value):
    marker = f">{label}</text>"
    pos = svg.find(marker)
    if pos == -1:
        raise ValueError(f"Could not find label: {label}")
    start = svg.find(">", pos + len(marker)) + 1
    end = svg.find("</text>", start)
    if start <= 0 or end == -1:
        raise ValueError(f"Could not find value for: {label}")
    return svg[:start] + str(value) + svg[end:]

def main():
    user = github_request(f"https://api.github.com/users/{USERNAME}")
    repositories = get_repositories()
    stats = {
        "REPOSITORIES": user.get("public_repos", 0),
        "STARS": sum(r.get("stargazers_count", 0) for r in repositories if not r.get("fork")),
        "FOLLOWERS": user.get("followers", 0),
        "CONTRIBUTIONS": get_contributions(),
    }
    for path in SVG_PATHS:
        svg = path.read_text(encoding="utf-8")
        for label, value in stats.items():
            svg = replace_stat(svg, label, value)
        path.write_text(svg, encoding="utf-8")
        print(f"Updated {path.name}")
    print(stats)

if __name__ == "__main__":
    main()
