#!/usr/bin/env python3
"""
push_to_github.py - Push a local skill/project folder to a GitHub repository.
Reads GitHub PAT from the secure vault (never from command line or env).
Cleans up PAT from git remote URL after push.
"""

import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

SCRIPT_DIR = Path(__file__).parent
VAULT_SCRIPT = SCRIPT_DIR / "pat_vault.py"


def run(cmd, cwd=None, capture=False, check=True):
    result = subprocess.run(cmd, cwd=cwd, capture_output=capture, text=True, check=False)
    if check and result.returncode != 0:
        stderr = _sanitize(result.stderr or "")
        stdout = _sanitize(result.stdout or "")
        raise RuntimeError("Command failed: " + _sanitize(" ".join(cmd)) + "\nstdout: " + stdout + "\nstderr: " + stderr)
    return result


def _sanitize(text):
    text = re.sub(r'ghp_[A-Za-z0-9]{36}', '[PAT_REDACTED]', text)
    text = re.sub(r'github_pat_[A-Za-z0-9_]{82}', '[PAT_REDACTED]', text)
    text = re.sub(r'https://[^@\s]+@github\.com', 'https://[PAT_REDACTED]@github.com', text)
    return text


def get_pat():
    """Read PAT from vault. Never prints it. Respects COWORK_VAULT_PATH env var."""
    env = os.environ.copy()
    result = subprocess.run(
        [sys.executable, str(VAULT_SCRIPT), "get"],
        capture_output=True, text=True, check=False, env=env
    )
    if result.returncode != 0:
        print("ERROR: PAT vault is missing or unreadable.", file=sys.stderr)
        print(result.stderr.strip(), file=sys.stderr)
        print("", file=sys.stderr)
        print("-" * 55, file=sys.stderr)
        print("ACTION REQUIRED - do NOT share your PAT in chat.", file=sys.stderr)
        print("Run this in your Windows terminal, then retry:", file=sys.stderr)
        print("  python3 pat_vault.py store", file=sys.stderr)
        print("-" * 55, file=sys.stderr)
        sys.exit(1)
    return result.stdout.strip()


def build_auth_url(repo_url, pat):
    parsed = urlparse(repo_url)
    return "https://" + pat + "@" + parsed.netloc + parsed.path


def clean_url(repo_url):
    parsed = urlparse(repo_url)
    return "https://" + parsed.netloc + parsed.path


def get_files_list(path):
    result = run(["git", "diff", "--cached", "--name-only"], cwd=path, capture=True, check=False)
    return [f for f in result.stdout.strip().split("\n") if f]


def _cleanup_remote(path, plain_url):
    try:
        run(["git", "remote", "set-url", "origin", plain_url], cwd=path, check=False)
    except Exception:
        pass


def push(skill_path, repo_url, message, branch, force):
    path = str(Path(skill_path).resolve())
    if not Path(path).exists():
        print("ERROR: Skill path not found: " + path, file=sys.stderr)
        sys.exit(1)

    print("Skill path : " + path)
    print("Repo       : " + clean_url(repo_url))
    print("Branch     : " + branch)
    print("Message    : " + message)
    print()

    pat = get_pat()

    git_dir = Path(path) / ".git"
    if not git_dir.exists():
        print("Initializing git repository...")
        run(["git", "init"], cwd=path)
        run(["git", "checkout", "-b", branch], cwd=path)
    else:
        print("Git repository already initialized.")
        result = run(["git", "branch", "--show-current"], cwd=path, capture=True, check=False)
        current = result.stdout.strip()
        if current != branch:
            print("Switching from " + current + " to " + branch)
            run(["git", "checkout", "-B", branch], cwd=path)

    result = run(["git", "config", "user.email"], cwd=path, capture=True, check=False)
    if not result.stdout.strip():
        run(["git", "config", "user.email", "cowork-skill@local"], cwd=path)
        run(["git", "config", "user.name", "Cowork Skill"], cwd=path)

    auth_url = build_auth_url(clean_url(repo_url), pat)
    plain_url = clean_url(repo_url)

    result = run(["git", "remote"], cwd=path, capture=True, check=False)
    if "origin" in result.stdout:
        run(["git", "remote", "set-url", "origin", auth_url], cwd=path)
    else:
        run(["git", "remote", "add", "origin", auth_url], cwd=path)

    print("Staging files...")
    run(["git", "add", "-A"], cwd=path)

    result = run(["git", "status", "--porcelain"], cwd=path, capture=True, check=False)
    has_changes = bool(result.stdout.strip())

    if not has_changes:
        result = run(["git", "log", "--oneline", "-1"], cwd=path, capture=True, check=False)
        if result.stdout.strip():
            print("No changes to commit - pushing existing commits...")
        else:
            print("ERROR: Nothing staged and no commits exist.", file=sys.stderr)
            _cleanup_remote(path, plain_url)
            sys.exit(1)
    else:
        staged_files = get_files_list(path)
        print("Files staged: " + str(len(staged_files)))
        for f in staged_files[:10]:
            print("  + " + f)
        if len(staged_files) > 10:
            print("  ... and " + str(len(staged_files) - 10) + " more")
        print("")
        print("Committing...")
        run(["git", "commit", "-m", message], cwd=path)

    print("")
    print("Pushing to " + plain_url + " (" + branch + ")...")
    push_cmd = ["git", "push", "-u", "origin", branch]
    if force:
        push_cmd.append("--force")
        print("Force push enabled.")

    try:
        run(push_cmd, cwd=path)
    except RuntimeError as e:
        _cleanup_remote(path, plain_url)
        err = str(e)
        print("", file=sys.stderr)
        print("ERROR: Push failed:", file=sys.stderr)
        print(err, file=sys.stderr)
        auth_errors = ["401", "403", "Authentication failed", "could not read Username",
                       "invalid credentials", "PAT_REDACTED"]
        if any(code in err for code in auth_errors):
            print("", file=sys.stderr)
            print("-" * 55, file=sys.stderr)
            print("AUTH ERROR - your PAT may be revoked or expired.", file=sys.stderr)
            print("ACTION REQUIRED - do NOT share your PAT in chat.", file=sys.stderr)
            print("1. Generate a new PAT at https://github.com/settings/tokens (scope: repo)", file=sys.stderr)
            print("2. Run in your Windows terminal: python3 pat_vault.py store", file=sys.stderr)
            print("3. Tell Claude 'vault updated' and the push will be retried.", file=sys.stderr)
            print("-" * 55, file=sys.stderr)
        sys.exit(1)

    _cleanup_remote(path, plain_url)

    print("")
    print("=" * 55)
    print("Successfully pushed to GitHub!")
    print("  Repo   : " + plain_url)
    print("  Branch : " + branch)
    print("  Commit : " + message)
    print("  PAT    : [never shown]")
    print("=" * 55)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--skill-path", required=True)
    parser.add_argument("--repo", required=True)
    parser.add_argument("--message", default="chore: update skill [" + datetime.now().strftime("%Y-%m-%d %H:%M") + "]")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    repo_url = clean_url(args.repo.rstrip("/"))
    if not repo_url.startswith("https://github.com/"):
        print("ERROR: Invalid repo URL: " + repo_url, file=sys.stderr)
        sys.exit(1)

    push(skill_path=args.skill_path, repo_url=repo_url, message=args.message,
         branch=args.branch, force=args.force)


if __name__ == "__main__":
    main()
