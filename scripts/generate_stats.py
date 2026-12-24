from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
import json
import os
import re
import sys

USERNAME = os.environ.get("GITHUB_USERNAME", "MRZANDIYEH-DEV")
TOKEN = os.environ.get("PROFILE_STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUTPUT = Path("assets/github-stats.svg")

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
        raise RuntimeError(
            "No API token found. Set PROFILE_STATS_TOKEN or use GITHUB_TOKEN."
        )

    body = json.dumps({"query": QUERY, "variables": variables}).encode("utf-8")
    request = Request(
        "https://api.github.com/graphql",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "Accept": "application/vnd.github+json",
            "User-Agent": "MRZANDIYEH-DEV-profile-stats",
        },
