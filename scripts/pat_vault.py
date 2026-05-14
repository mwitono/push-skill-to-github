#!/usr/bin/env python3
"""
pat_vault.py - Secure GitHub PAT storage for push-skill-to-github skill.

PAT is stored in ~/.config/cowork-skills/github_pat.enc by default.
Override with env var: COWORK_VAULT_PATH=/path/to/github_pat.enc

Usage:
    python3 pat_vault.py store              # Prompt for PAT interactively (secure)
    python3 pat_vault.py store-value <pat>  # Store a PAT value directly
    python3 pat_vault.py get                # Returns PAT on stdout (for scripts only)
    python3 pat_vault.py check              # Check if vault exists
    python3 pat_vault.py delete             # Remove the stored PAT
"""

import sys
import os
import stat
import base64
import getpass
from pathlib import Path

_env_vault = os.environ.get("COWORK_VAULT_PATH")
if _env_vault:
    VAULT_FILE = Path(_env_vault)
    VAULT_DIR = VAULT_FILE.parent
else:
    VAULT_DIR = Path.home() / ".config" / "cowork-skills"
    VAULT_FILE = VAULT_DIR / "github_pat.enc"


def _encode(value):
    key = b"cowork-skill-vault-2026"
    raw = value.encode("utf-8")
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    return base64.b64encode(xored)


def _decode(data):
    key = b"cowork-skill-vault-2026"
    raw = base64.b64decode(data)
    xored = bytes(b ^ key[i % len(key)] for i, b in enumerate(raw))
    return xored.decode("utf-8")


def _ensure_vault_dir():
    VAULT_DIR.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(VAULT_DIR, stat.S_IRWXU)
    except Exception:
        pass


def store_pat(pat):
    pat = pat.strip()
    if not pat:
        print("ERROR: PAT cannot be empty.", file=sys.stderr)
        sys.exit(1)
    if not pat.startswith("ghp_") and not pat.startswith("github_pat_"):
        print("WARNING: PAT does not look like a GitHub token.", file=sys.stderr)
    _ensure_vault_dir()
    encoded = _encode(pat)
    VAULT_FILE.write_bytes(encoded)
    try:
        os.chmod(VAULT_FILE, stat.S_IRUSR | stat.S_IWUSR)
    except Exception:
        pass
    print("PAT stored securely at " + str(VAULT_FILE))
    print("The PAT value was NOT printed.")


def get_pat():
    if not VAULT_FILE.exists():
        print("ERROR: PAT vault not found. Run: python3 pat_vault.py store", file=sys.stderr)
        sys.exit(1)
    data = VAULT_FILE.read_bytes()
    return _decode(data)


def check_vault():
    if VAULT_FILE.exists():
        print("PAT vault exists at " + str(VAULT_FILE))
        sys.exit(0)
    else:
        print("PAT vault not found at " + str(VAULT_FILE))
        sys.exit(1)


def delete_vault():
    if VAULT_FILE.exists():
        VAULT_FILE.unlink()
        print("PAT vault deleted from " + str(VAULT_FILE))
    else:
        print("No PAT vault found - nothing to delete.")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    command = sys.argv[1]

    if command == "store":
        print("Enter your GitHub PAT (input will be hidden):")
        try:
            pat = getpass.getpass(prompt="PAT: ")
        except (KeyboardInterrupt, EOFError):
            print("\nAborted.", file=sys.stderr)
            sys.exit(1)
        store_pat(pat)

    elif command == "store-value":
        if len(sys.argv) < 3:
            print("ERROR: Missing PAT value.", file=sys.stderr)
            sys.exit(1)
        pat = sys.argv[2]
        store_pat(pat)
        print("")
        print("WARNING: This PAT was passed as a command-line argument.")
        print("Command-line arguments may appear in shell history.")
        print("Please revoke this PAT at https://github.com/settings/tokens")
        print("and generate a new one, then store it with: python3 pat_vault.py store")

    elif command == "get":
        pat = get_pat()
        sys.stdout.write(pat)

    elif command == "check":
        check_vault()

    elif command == "delete":
        confirm = input("Are you sure you want to delete the stored PAT? (yes/no): ")
        if confirm.strip().lower() == "yes":
            delete_vault()
        else:
            print("Aborted.")

    else:
        print("Unknown command: " + command, file=sys.stderr)
        print(__doc__)
        sys.exit(1)


if __name__ == "__main__":
    main()
