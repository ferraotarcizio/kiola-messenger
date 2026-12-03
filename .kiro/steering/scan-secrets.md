---
inclusion: manual
description: "Manual command: searches tracked and untracked (non-ignored) files for API keys, private keys and Turnstile keys. Run it before every push and before making the repository public."
---
Run this command from the repository root and report the result:

`git grep -nIE --untracked "(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|BEGIN (RSA|OPENSSH|PRIVATE) KEY|0x4AAAA[A-Za-z0-9_-]+)" -- . ":!*.example"`

No output (exit code 1) means that nothing was found. For each match, give the file and line, say what kind of secret it looks like, and say whether the file is tracked by Git. Do not print the secret itself: show only the first four characters. Do not change any file.

Also run `git check-ignore -v backend/.env frontend/.env.local` and confirm that both files are ignored. The local development database role `mcp_readonly` (password equal to its name, see `backend/scripts/mcp_readonly_role.sql`) is a known, read-only, local-only credential and is not a finding.
