        messages = "; ".join(
            item.get("message", "Unknown GraphQL error")
            for item in payload["errors"]
        )
        raise RuntimeError(f"GitHub GraphQL error: {messages}")

    user = payload.get("data", {}).get("user")
    if user is None:
        raise RuntimeError(
            f"GitHub user '{USERNAME}' was not found or is not accessible."
        )
    return user


def fetch_stats():
    now = datetime.now(timezone.utc)
    year_start = datetime(now.year, 1, 1, tzinfo=timezone.utc)

    after = None
    repo_count = 0
    total_stars = 0
    followers = None
    contributions = None

    while True:
        user = graphql({
            "login": USERNAME,
            "from": year_start.isoformat(),
            "to": now.isoformat(),
            "after": after,
        })

        followers = user["followers"]["totalCount"]
        contributions = user["contributionsCollection"][
            "contributionCalendar"
        ]["totalContributions"]

        repositories = user["repositories"]
        repo_count = repositories["totalCount"]
        total_stars += sum(
            repository["stargazerCount"]
            for repository in repositories["nodes"]
        )

        page_info = repositories["pageInfo"]
        if not page_info["hasNextPage"]:
            break

        after = page_info["endCursor"]
        if not after:
            raise RuntimeError("GitHub returned hasNextPage without an endCursor.")

    return {
        "repositories": repo_count,
        "stars": total_stars,
        "followers": followers,
        "contributions": contributions,
        "updated": now.strftime("%Y-%m-%d %H:%M UTC"),
    }


def update_svg(stats):
    if not OUTPUT.is_file():
