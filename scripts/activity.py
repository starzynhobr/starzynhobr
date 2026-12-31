"""Collect public project activity using the GitHub CLI. No user or commit details."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

OWNER = "starzynhobr"
PROJECTS = ["gf-ui-editor", "stz-downloader", "stzlyrics-python", "gf-suite"]
TARGET = Path("assets/city.json")


def fetch(path, paginate=True):
    cmd = ["gh", "api", path + ("&" if "?" in path else "?") + "per_page=100"]
    if paginate:
        cmd += ["--paginate", "--slurp"]
    data = json.loads(subprocess.check_output(cmd))
    return [item for page in data for item in page] if paginate else data


def collect():
    repos = [
        dict(name=r["name"], language=r["language"], fork=r["fork"],
             stargazersCount=r["stargazers_count"], createdAt=r["created_at"])
        for r in fetch(f"users/{OWNER}/repos?type=public&sort=full_name")
        if r["visibility"] == "public" and not r["private"]
    ]
    releases, activity = {}, {}
    for name in PROJECTS:
        if not any(r["name"] == name for r in repos):
            raise ValueError(f"Missing public project: {name}")
        base = f"repos/{OWNER}/{name}"
        releases[name] = [
            dict(id=r["id"], tag=r["tag_name"], publishedAt=r["published_at"],
                 assets=[dict(name=a["name"], downloadCount=a["download_count"]) for a in r["assets"]])
            for r in fetch(base + "/releases") if not r["draft"] and not r["prerelease"]
        ]
        dates = [c["commit"]["author"]["date"] for c in fetch(base + "/commits", False)]
        activity[name] = dict(activeDays=len({d[:10] for d in dates}), lastCommitAt=dates[0])

    return dict(schemaVersion=1, user=OWNER, source="github-public-api",
                repos=repos, releases=releases, repoActivity=activity)


if __name__ == "__main__":
    data = collect()
    previous = json.loads(TARGET.read_bytes()) if TARGET.exists() else {}
    previous.pop("collectedAt", None)
    if data != previous:
        data["collectedAt"] = datetime.now(timezone.utc).isoformat()
        TARGET.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
