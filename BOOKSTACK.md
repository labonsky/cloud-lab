# Optional BookStack publication

Git holds the reviewed content. Only the numbered Markdown pages directly under docs/ are synchronized. Keep private operational notes in a separate book. Leave the repository variable BOOKSTACK_PUBLISH unset to keep all checks offline.

## Preview locally

Use an existing or empty private book named **OPCP Homelab**. Grant a dedicated account API access and permission to view this book and read, create and update its pages. Check inherited permissions. Create an expiring token and obtain the book ID from the authenticated books API. Use Bash with the canonical HTTPS URL and numeric ID.

```bash
python3 publish.py --check
python3 -m unittest -q
export BOOKSTACK_URL=https://bookstack.example.org
export BOOKSTACK_BOOK_ID=42
read -rsp 'Token ID ' BOOKSTACK_TOKEN_ID && echo
read -rsp 'Token secret ' BOOKSTACK_TOKEN_SECRET && echo
export BOOKSTACK_TOKEN_ID BOOKSTACK_TOKEN_SECRET
python3 publish.py
```

For an empty book expect seven planned creates. Existing managed pages should show updates or no changes. Review every file under docs/ before publishing. To publish from the local CLI, run the following. Alternatively let the first protected pipeline seed it.

```bash
python3 publish.py --apply
python3 publish.py
unset BOOKSTACK_TOKEN_ID BOOKSTACK_TOKEN_SECRET
```

## Enable on GitHub

Create an environment named bookstack restricted to main. Add BOOKSTACK_URL, BOOKSTACK_BOOK_ID, BOOKSTACK_TOKEN_ID and BOOKSTACK_TOKEN_SECRET as environment secrets. Review changes to the publisher, tests and workflow before merging. Set the repository variable BOOKSTACK_PUBLISH to 1 only when ready. A push to main runs validation before publishing. Pull requests run offline checks only. Remove the variable to pause. Confirm the final preview reports zero changes.

## Operating rules

- Git owns the flat book. Each docs/NN-slug.md starts with a unique, stable '# NN Title'. Edit the body in Git. Never add chapters or rename titles automatically. The publisher reads book contents, then each page, and checks its footer against its Markdown. It never deletes. New files are published automatically. No attachment uploads or link rewriting.
- A manual edit, changed editor format, extra page or title mismatch stops the next preflight. Copy useful remote changes into Git, restore the prior managed version using BookStack history, then preview again. For an intended removal, archive the page outside this book manually. Avoid concurrent edits during a publish. The digest detects ordinary edits and is not an authentication mechanism.
- For a failed write or timeout, preview again before retrying the latest commit. Writes are per page. For 401/403 check expiry, API permission and book access. For 404 check the canonical site base including any subpath, without /api. Redirects are refused. For 429 wait and retry. To roll back a bad body edit, revert the Git commit and merge it.
- Publish only reviewed summaries. Never put secrets, raw log dumps, tenant data, private endpoints or state in docs/. The script does not redact content. Keep raw artifacts in private/ outside Git tracking. A disconnected lab produces local notes. Transfer only reviewed Markdown to the connected repo after the drill. Never give the isolated network an exception for the VPS.

[BookStack API reference](https://demo.bookstackapp.com/api/docs)
