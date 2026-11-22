---
inclusion: manual
description: "Manual button: asks the agent to review the changed backend Python files for N+1 queries and other project rules (rules.md and response_pattern.md)."
---

Review the backend Python files changed since the last commit (use `git diff HEAD --name-only -- backend/app`, plus untracked files under backend/app). Check them against .kiro/steering/rules.md and .kiro/steering/response_pattern.md and report only real problems, with file and line: 1) N+1 queries: queries or lazy relationship access inside loops or comprehensions, relationships read without joinedload/selectinload, commits inside loops. 2) List endpoints that are not paginated (except GET /billing/countries, which is intentionally unpaginated). 3) Business-logic endpoints that do not return the {success, message, local} envelope. 4) Comments or docstrings not in English. Do not change any file; only report, and say clearly when everything is fine.
