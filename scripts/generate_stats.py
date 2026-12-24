from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import json, os, sys, html

USERNAME = os.environ.get("GITHUB_USERNAME", "MRZANDIYEH-DEV")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUTPUT = Path("assets/github-stats.svg")

COLUMNS = [
    (12,-180,8,"10101010"),(55,-300,11,"01011010"),(100,-100,9,"11010011"),
    (145,-250,12,"01101010"),(190,-350,10,"10011010"),(235,-150,7,"01010110"),
    (280,-400,13,"10110010"),(325,-200,9,"01101010"),(370,-320,11,"10100110"),
    (415,-100,8,"01011010"),(460,-270,12,"11001011"),(505,-380,10,"01010110"),
    (550,-160,7,"10101101"),(595,-300,13,"01010101"),(640,-120,9,"10110100"),
    (685,-350,11,"01011010"),(730,-220,8,"10100101"),(775,-400,12,"01101010"),
    (820,-140,10,"10101011"),(865,-300,9,"01010110"),(910,-180,7,"11010101"),
    (955,-380,13,"01011010"),(1000,-120,10,"10101001"),(1045,-280,8,"01101010"),
    (1090,-400,11,"10110101"),(1135,-160,9,"01010110"),(1180,-320,12,"10101010"),
]

def graphql(query, variables):
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing.")
    body = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = Request("https://api.github.com/graphql", data=body, method="POST", headers={
        "Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json",
        "User-Agent": "obsidian-crimson-profile-stats"
    })
    try:
        with urlopen(req, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError) as exc:
        raise RuntimeError(f"GitHub API request failed: {exc}") from exc
    if payload.get("errors"):
        raise RuntimeError("; ".join(e.get("message", "GraphQL error") for e in payload["errors"]))
    return payload["data"]["user"]

def fetch_stats():
    now = datetime.now(timezone.utc)
    year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
    
    query = '''
    query($login: String!, $from: DateTime!, $to: DateTime!, $after: String) {
      user(login: $login) {
        followers { totalCount }
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar { totalContributions }
        }
        repositories(first: 100, after: $after, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) {
          totalCount
          nodes { stargazerCount }
          pageInfo { hasNextPage endCursor }
        }
      }
    }
    '''
