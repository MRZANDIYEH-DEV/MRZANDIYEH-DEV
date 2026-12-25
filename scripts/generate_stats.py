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
TOKEN = os.environ.get("GITHUB_TOKEN")
SVG_PATH = Path("assets/github-stats.svg")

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


def github_graphql(variables):
    if not TOKEN:
        raise RuntimeError(
            "GITHUB_TOKEN is missing. Check the workflow env configuration."
        )

    request_body = json.dumps({
        "query": QUERY,
        "variables": variables,
    }).encode("utf-8")

    request = Request(
        "https://api.github.com/graphql",
        data=request_body,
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
            payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"GitHub API returned HTTP {error.code}: {detail}"
        ) from error
    except URLError as error:
        raise RuntimeError(f"Could not connect to GitHub API: {error}") from error

    if payload.get("errors"):
        messages = "; ".join(
            item.get("message", "Unknown GraphQL error")
            for item in payload["errors"]
        )
        raise RuntimeError(f"GitHub GraphQL error: {messages}")

    user = payload.get("data", {}).get("user")
    if user is None:
        raise RuntimeError(
            f"GitHub user '{USERNAME}' was not returned by the API."
        )

    return user


def fetch_stats():
    now = datetime.now(timezone.utc)
    year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc)

    cursor = None
    repository_count = 0
    stars_total = 0
    followers_total = 0
    contributions_total = 0

    while True:
        user = github_graphql({
            "login": USERNAME,
            "from": year_start.isoformat(),
            "to": now.isoformat(),
            "after": cursor,
        })

        followers_total = user["followers"]["totalCount"]
        contributions_total = user["contributionsCollection"][
            "contributionCalendar"
        ]["totalContributions"]

        repositories = user["repositories"]
        repository_count = repositories["totalCount"]
        stars_total += sum(
            repository["stargazerCount"]
            for repository in repositories["nodes"]
        )

        page_info = repositories["pageInfo"]
        if not page_info["hasNextPage"]:
            break

        cursor = page_info["endCursor"]
        if not cursor:
            raise RuntimeError(
                "GitHub API says another repository page exists but returned no cursor."
            )

    return {
        "repositories": repository_count,
        "stars": stars_total,
        "followers": followers_total,
        "contributions": contributions_total,
        "updated": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def replace_stat_placeholders(svg_text, stats):
    # The existing SVG has four cards, each with a single -- value.
    pattern = re.compile(r"(<text\b[^>]*>)--(</text>)")
    matches = list(pattern.finditer(svg_text))

    if len(matches) != 4:
        raise RuntimeError(
            "Expected exactly four '--' statistic placeholders in "
            f"{SVG_PATH}, but found {len(matches)}. "
            "No SVG changes were written."
        )

    values = [
        f'{stats["repositories"]:,}',
        f'{stats["stars"]:,}',
        f'{stats["followers"]:,}',
        f'{stats["contributions"]:,}',
    ]
    value_iterator = iter(values)

    updated_svg = pattern.sub(
        lambda match: match.group(1)
        + next(value_iterator)
        + match.group(2),
        svg_text,
    )

    footer_pattern = re.compile(
        r"(<text\b[^>]*>)UPDATED:.*?UTC(</text>)"
    )
    updated_svg, count = footer_pattern.subn(
        lambda match: match.group(1)
        + "UPDATED: "
        + html.escape(stats["updated"])
        + match.group(2),
        updated_svg,
        count=1,
    )

    if count != 1:
        raise RuntimeError(
            "Could not locate the UPDATED footer in the SVG. "
            "No SVG changes were written."
        )

    return updated_svg


def main():
    if not SVG_PATH.is_file():
        raise RuntimeError(f"SVG template not found: {SVG_PATH}")

    stats = fetch_stats()

    original_svg = SVG_PATH.read_text(encoding="utf-8")
    updated_svg = replace_stat_placeholders(original_svg, stats)

    if updated_svg == original_svg:
        print("Statistics are unchanged; fetched values match the SVG.")
    else:
        SVG_PATH.write_text(updated_svg, encoding="utf-8")
        print("GitHub statistics updated successfully.")

    print(f'Public repositories: {stats["repositories"]}')
    print(f'Total stars:         {stats["stars"]}')
    print(f'Followers:           {stats["followers"]}')
    print(f'Contributions:       {stats["contributions"]}')
    print(f'Updated:             {stats["updated"]}')


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"ERROR: {error}", file=sys.stderr)
        sys.exit(1)
