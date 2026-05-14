---
name: push-skill-to-github
description: >
  Push a skill folder to a GitHub repository securely. Use this skill whenever the user wants to
  push, upload, publish, sync, or commit a skill (or any project folder) to GitHub. Also triggers
  when the user says "push to GitHub", "upload skill to repo", "commit and push", "sync skill to
  GitHub", or provides a GitHub repo URL alongside a skill name or folder path. This skill handles
  PAT (Personal Access Token) storage securely — the token is NEVER shown in chat or logs.
  Always use this skill for any GitHub push operation to avoid exposing credentials in conversation.
---

# Push Skill to GitHub

Pushes a local skill folder to a GitHub repository. Handles git init, commit, and push — with
the GitHub PAT stored securely in a local vault file, never typed in chat again.

---

## ⛔ ABSOLUTE RULE — Read This First

**NEVER ask the user to share, paste, or type their GitHub PAT in chat. Ever.**

This applies to ALL situations, including:
- First-time setup
- PAT rotation after revocation
- Auth failures (401, 403, "credentials invalid")
- Any other authentication error

When a PAT is needed or has expired, the ONLY correct response is to instruct
the user to run `python3 pat_vault.py store` in their own Windows terminal and
then tell Claude when done. Claude never needs to see the PAT value.

If the push script outputs an auth error, copy the action instructions from the
script output and relay them to the user — do NOT improvise by asking for the PAT.

---

## Quick Decision

| Situation | Action |
|---|---|
| First time using this skill | → [Step 1: Store PAT](#step-1-store-pat-first-time-only) |
| PAT already stored, push a skill | → [Step 2: Create Repo + Push](#step-2-create-repo--push) |
| Repo already exists, just push | → [Step 3: Push Only](#step-3-push-only) |
| PAT revoked / auth error | → [PAT Rotation](#pat-rotation--auth-errors) |
| Push fails with non-auth error | → [Troubleshooting](#troubleshooting) |

---

## PAT Vault Location

The GitHub PAT is stored in a local file on the user's Windows machine:

```
C:\Users\<username>\.config\cowork-skills\github_pat.enc
```

**Important — two different `~` values exist:**
- On Windows (user's terminal): `~` = `C:\Users\mwitono` → vault is accessible
- In Claude's Linux bash sandbox: `~` = `/root` → vault is NOT accessible here

To bridge this gap, the push script accepts a `COWORK_VAULT_PATH` environment
variable pointing to the vault file's mounted path in the sandbox. Always set
this when running `push_to_github.py` from the bash sandbox (see Step 2b below).

---

## Step 1: Store PAT (First Time Only)

The user must run this in their **Windows terminal** (not in Claude's sandbox):

```bash
python3 pat_vault.py store
```

The script prompts for the PAT with hidden input (like a password). Claude never
sees it. When done, the user says "stored" and Claude proceeds.

Required PAT scope: `repo` (full control of private repositories).
Generate at: https://github.com/settings/tokens

---

## Step 2: Create Repo + Push

### Inputs needed from the user

1. **Skill folder path** — e.g. `/home/claude/my-skill/` (path in the sandbox)
2. **GitHub username** — e.g. `mwitono`
3. **Repo name** — defaults to the skill folder name
4. **Visibility** — public or private (default: public)
5. **Commit message** (optional — auto-generated if not provided)

### 2a — Create the GitHub repo via browser

Use Claude-in-Chrome to navigate to `https://github.com/new` and create the repo:

1. Get tab ID: call `tabs_context_mcp`
2. Navigate to `https://github.com/new`
3. Take a screenshot to confirm the page loaded
4. Fill in the **Repository name** field with the repo name
5. Optionally fill in **Description** (use the skill's description from SKILL.md)
6. Select **Public** or **Private**
7. **IMPORTANT: Do NOT check "Add a README file"** — repo must be empty for push to work
8. Click **Create repository**
9. Take a screenshot to confirm creation — look for the repo URL or "Quick setup" page
10. Extract the final repo URL (e.g. `https://github.com/username/repo-name`)

### 2b — Push the skill (from bash sandbox)

The vault lives on the Windows machine. Bridge the gap by setting `COWORK_VAULT_PATH`
to the mounted Windows vault path (the sandbox mounts the outputs folder, but the
vault is in the user's Windows home). The reliable approach: copy the vault to the
outputs mount so the sandbox can read it.

**One-time setup to make vault accessible from sandbox:**

Ask the user to run this in their Windows terminal once after storing the PAT:
```bash
# Copy vault to outputs folder so sandbox can read it
copy "C:\Users\mwitono\.config\cowork-skills\github_pat.enc" ^
     "C:\Users\mwitono\AppData\Roaming\Claude\...\outputs\github_pat.enc"
```
(Use the actual outputs folder path shown in Cowork)

Then in the bash sandbox, set the env var when running the push:
```bash
COWORK_VAULT_PATH=/sessions/.../mnt/outputs/github_pat.enc \
python3 /path/to/push_to_github.py \
  --skill-path "/home/claude/my-skill" \
  --repo "https://github.com/username/repo-name" \
  --message "feat: add my-skill" \
  --branch "main"
```

**Alternative: ask user to run push_to_github.py on their Windows machine**

If vault bridging is too complex, ask the user to run the push script locally:
```bash
python3 push_to_github.py ^
  --skill-path "C:\path\to\skill" ^
  --repo "https://github.com/username/repo-name" ^
  --message "feat: add my-skill" ^
  --branch "main"
```
The user reports back the output. Claude then confirms success or diagnoses errors.

The script will:
1. Read the PAT from vault (never prints it)
2. Init git if needed, set branch to `main`
3. Set remote with PAT embedded in URL (in memory only)
4. Stage all files, commit, push
5. Remove PAT from remote URL immediately after push

### What to tell the user after success

```
✅ Created repo: https://github.com/username/repo-name
✅ Pushed to GitHub
   Branch : main
   Commit : "feat: add my-skill"
   Files  : [list]
```

---

## Step 3: Push Only

Use this when the repo already exists on GitHub. Same command as Step 2b.

---

## PAT Rotation / Auth Errors

When a push fails with 401, 403, "Authentication failed", or "credentials invalid":

**What Claude must say to the user — word for word:**

> Your PAT appears to be revoked or expired. Please do NOT share it in chat.
> Instead, run this in your Windows terminal:
>
> ```
> python3 pat_vault.py store
> ```
>
> When done, tell me and I'll retry the push.

**What Claude must NOT do:**
- Ask "can you share your new PAT?"
- Ask "please paste your token"
- Suggest any workaround that involves the PAT appearing in chat

After the user says "done" or "stored", retry the push immediately.

---

## Script Paths

When using this skill, find