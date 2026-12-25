from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import os
import re
import sys
import html

USERNAME = os.environ.get("GITHUB_USERNAME", "MRZANDIYEH-DEV")
TOKEN = os.environ.get("PROFILE_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
SVG_PATH = Path("assets/github-stats.svg")
API_URL = "https://api.github.com/graphql"

QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!, $after: String) {
  user(login: $login) {
    followers { totalCount }
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar { totalContributions }
    }
    repositories(
      first: 100,
      after: $after,
      ownerAffiliations: OWNER,
      privacy: PUBLIC,
      isFork: false
    ) {
      totalCount
      nodes { stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

def graphql(variables):
    if not TOKEN:
        raise RuntimeError("Missing token: set PROFILE_STATS_TOKEN or GITHUB_TOKEN.")
    payload = json.dumps({"query": QUERY, "variables": variables}).encode("utf-8")
    request = Request(
        API_URL,
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "MRZANDIYEH-DEV-profile-stats",
        },
    )
    try:
        with urlopen(request, timeout=30) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        details = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub API HTTP {exc.code}: {details[:1200]}") from exc
    except URLError as exc:
        raise RuntimeError(f"Could not reach GitHub API: {exc}") from exc

    if result.get("errors"):
        messages = "; ".join(
            item.get("message", "Unknown GraphQL error")
            for item in result["errors"]
        )
        raise RuntimeError(f"GitHub GraphQL error: {messages}")
    if not result.get("data", {}).get("user"):
        raise RuntimeError(f"GitHub user '{USERNAME}' was not found or is inaccessible.")
    return result["data"]["user"]


def fetch_stats():
    now = datetime.now(timezone.utc)
    year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
    variables = {
        "login": USERNAME,
        "from": year_start.isoformat().replace("+00:00", "Z"),
        "to": now.isoformat().replace("+00:00", "Z"),
        "after": None,
    }

    user = None
    stars = 0
    repo_count = 0

    while True:
        user = graphql(variables)
        repos = user["repositories"]
        repo_count = repos["totalCount"]
        stars += sum(repo["stargazerCount"] for repo in repos["nodes"])
        page = repos["pageInfo"]
        if not page["hasNextPage"]:
            break
        variables["after"] = page["endCursor"]

    contributions = user["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    return {
        "repositories": repo_count,
        "stars": stars,
        "followers": user["followers"]["totalCount"],
        "contributions": contributions,
    }


def replace_metric(svg, label, value):
    # Replace the value immediately following a known card label.
    # This works both on the initial '--' SVG and on later daily updates.
    pattern = (
        r"(<text\b[^>]*>\s*" + re.escape(label) +
        r"\s*</text>\s*<text\b[^>]*>)[^<]*(</text>)"
    )
    updated, count = re.subn(
        pattern,
        lambda match: match.group(1) + html.escape(str(value)) + match.group(2),
        svg,
        count=1,
        flags=re.IGNORECASE,
    )
    if count != 1:
        raise RuntimeError(
            f"Could not find the value field after SVG label '{label}'. "
            "The SVG card labels may have changed."
        )
    return updated


def update_svg(stats):
    if not SVG_PATH.is_file():
        raise RuntimeError(f"SVG file not found: {SVG_PATH}")
    svg = SVG_PATH.read_text(encoding="utf-8")

    labels = {
        "PUBLIC REPOSITORIES": stats["repositories"],
        "TOTAL STARS EARNED": stats["stars"],
        "FOLLOWERS": stats["followers"],
        "CONTRIBUTIONS THIS YEAR": stats["contributions"],
    }
    for label, value in labels.items():
        svg = replace_metric(svg, label, f"{value:,}")

    updated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    footer_pattern = r"(<text\b[^>]*>\s*UPDATED:\s*)[^<]*(</text>)"
    svg, footer_count = re.subn(
        footer_pattern,
        lambda match: match.group(1) + updated_at + match.group(2),
        svg,
        count=1,
        flags=re.IGNORECASE,
    )
    if footer_count == 0:
        print("Warning: update timestamp footer was not found; stats were still updated.")

    # Validate XML before writing, so a bad replacement never corrupts the SVG.
    import xml.etree.ElementTree as ET
    ET.fromstring(svg)
    SVG_PATH.write_text(svg, encoding="utf-8")
    print("GitHub statistics updated successfully:")
    for key, value in stats.items():
        print(f"  {key}: {value:,}")
    print(f"  updated_at_utc: {updated_at}")


def main():
    print(f"Fetching public GitHub statistics for {USERNAME}...")
    stats = fetch_stats()
    update_svg(stats)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
