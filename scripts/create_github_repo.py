#!/usr/bin/env python3
"""
create_github_repo.py — Create a GitHub repo via the GitHub API using the stored PAT.

This is called by the push workflow when the repo doesn't exist yet.
Falls back to printing a browser URL if the API is blocked.

Usage:
    python3 create_github_repo.py --name my-skill --description "My skill description" [--private]
"""

import argparse
import json
import subprocess
import sys
import urllib.request
import urllib.error
from pathlib import Path

SCRIPT_DIR = Path(__file__).parent
VAULT_SCRIPT = SCRIPT_DIR / "pat_vault.py"


def get_pat() -> str:
    result = subprocess.run(
        [sys.executable, str(VAULT_SCRIPT), "get"],
        capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        print("❌ PAT vault not found. Run: python3 pat_vault.py store", file=sys.stderr)
        sys.exit(1)
    return result.stdout.strip()


def get_github_username(pat: str) -> str:
    """Get the authenticated GitHub username."""
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={
            "Authorization": f"token {pat}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "cowork-skill"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read())
            return data.get("login", "")
    except Exception:
        return ""


def create_repo(name: str, description: str, private: bool) -> dict:
    """Create a GitHub repo via API. Returns repo info dict."""
    pat = get_pat()

    payload = json.dumps({
        "name": name,
        "description": description,
        "private": private,
        "auto_init": False
    }).encode("utf-8")

    req = urllib.request.Request(
        "https://api.github.com/user/repos",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"token {pat}",
            "Accept": "application/vnd.github+json",
            "Content-Type": "application/json",
            "User-Agent": "cowork-skill"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read())
            return {"success": True, "url": data.get("html_url", ""), "data": data}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8")
        try:
            err = json.loads(body)
        except Exception:
            err = {"message": body}

        # Handle "already exists" gracefully
        if e.code == 422 and "already exists" in err.get("message", ""):
            # Get username to build the URL
            username = get_github_username(pat)
            url = f"https://github.com/{username}/{name}"
            return {"success": True, "url": url, "already_exists": True}

        return {"success": False, "error": err.get("message", str(e)), "code": e.code}
    except Exception as e:
        return {"success": False, "error": str(e), "code": 0}


def main():
    parser = argparse.ArgumentParser(description="Create a GitHub repo using the stored PAT.")
    parser.add_argument("--name", required=True, help="Repository name")
    parser.add_argument("--description", default="", help="Repository description")
    parser.add_argument("--private", action="store_true", help="Make repo private")
    args = parser.parse_args()

    result = create_repo(args.name, args.description, args.private)

    if result["success"]:
        if result.get("already_exists"):
            print(f"ℹ️  Repo already exists: {result['url']}")
        else:
            print(f"✅ Repo created: {result['url']}")
        # Print just the URL on the last line for easy parsing
        print(result["url"])
        sys.exit(0)
    else:
        code = result.get("code", 0)
        error = result.get("error", "Unknown error")

        if code in (0, -1) or "Name or service not known" in error or "urlopen error" in error:
            # Network blocked — instruct browser fallback
            print("⚠️  GitHub API not reachable from this environment.", file=sys.stderr)
            print("   Use Claude-in-Chrome to create the repo at:", file=sys.stderr)
            print(f"   https://github.com/new", file=sys.stderr)
            print(f"   Repo name: {args.name}", file=sys.stderr)
            sys.exit(2)  # Exit code 2 = browser fallback needed
        else:
            print(f"❌ Failed to create repo: {error} (HTTP {code})", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
