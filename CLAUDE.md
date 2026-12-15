# Notes for Claude

## Never ship personal information

Nothing personal about the maintainer goes into PR titles or descriptions, commit messages, issues, comments, screenshots or committed files:

- no real names, emails, phone numbers or account details;
- no local paths such as `/Users/<name>/...` (strip them from pasted logs and warnings; use repo-relative paths);
- no hint of where anyone lives: don't single out one neighbourhood as the running example or default view. Describe examples generically ("one Çankaya mahalle") or pick them from another city.

Every neighbourhood stays in the data and on the site. The rule is about how PR and commit text single places out, not about the data.

Before `gh pr create`, `gh pr edit` or a commit, check the text against this list.

## Shipping

Ship small PRs often: branch, PR, wait for checks, merge, then confirm the live files match `site/`. Never force-push.
