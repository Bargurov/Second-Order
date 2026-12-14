## Isolated research intake

A prospective source-quality exercise for a future study. No account can browse the intake in the app. This
does not amend an earlier study, select an article, admit a hypothesis, run a writer or calculate a score.
A zero count is a valid outcome. Never mix an older collection with this one.

### Before collection

Use a separate operator checkout with Python 3.12. The primary repository named by --project must be the
one holding the ordinary Desk files. A linked worktree or a directory without data is refused. The operator
must check the resolved path in the preview. Choosing another complete clone can still omit actual usage.

    python -m second_order research-intake sources
    python -m second_order research-intake plan --project PRIMARY --start YYYY-MM-DD --source eia-todayinenergy --source eia-press --interval-minutes 180
    python -m second_order research-intake example --out EXAMPLE.html

These commands are offline. The example uses invented counts. The preview prints a SHA-256 over the settings,
including source addresses and use basis, primary project path, date bounds, limits and hashes of the collection
code. This digest binds a plan. It does not authenticate a person. Record the approval independently.

Use --exclude-file FILE on both plan and seal to pin a JSON list of URL SHA-256s observed in an earlier
source check. These addresses are never queued or counted. The selected plan includes the review rules.
Keep the list and printed plan private. Check the hash of the list and the final plan before activation.

The only selectable feeds are the two EIA subscriptions. See https://www.eia.gov/tools/rssfeeds/ and
https://www.eia.gov/about/copyrights_reuse.php. Before live use, verify publisher access, terms and layouts.
The parser uses a narrow set of addresses and refuses redirects and suspected third-party material. A rule
passing cannot establish rights by itself. No feed summary substitutes for an article. DOE and Federal Register
are disabled previews. Policy documents stay separate from stories.

### Operator actions

After approval, repeat the plan arguments with seal in place of plan and add the two arguments
--vault PRIVATE and --approve-plan SHA256. Use an empty local directory outside all checkouts, synced folders,
published directories and ordinary project backups. Seal before the first UTC midnight. Only that plan can be
used, for 30 complete UTC days with the end excluded. Seal is offline. Protect this directory with local
permissions and disk encryption. The files contain original bytes and readable text without application encryption.

    python -m second_order research-intake collect --vault PRIVATE --approve-plan SHA256
    python -m second_order research-intake watch --vault PRIVATE --approve-plan SHA256
    python -m second_order research-intake status --vault PRIVATE
    python -m second_order research-intake dashboard --vault PRIVATE --out NEW.html

Only collect and watch request publisher material. Use one operator. Collect runs one due poll. Watch runs in
the foreground, waits until opening, prints cumulative operating counts to stderr after each poll and stops at
close. It installs no service. Restarting skips missed polls. The minimum interval is 60 to 1440 minutes as
chosen in the plan, default 180. Each poll claims its place before requesting each selected feed once and up
to 30 article responses across feeds, with spacing on the same host. A response may be at most 4 MB before
the more restrictive parser limits. Do not count repeated failures or deferrals as distinct articles.

Append the first discovery with its feed digest and native identifiers. Retain additional identifiers on later
polls. Try newer items first. A rights refusal ends attempts for that URL. Other failures can be retried on
later polls even after feed rollover, up to three total attempts per URL. Keep the
first accepted capture per publication URL. The receipt timestamp follows the complete download. Rejected
material leaves a failure category without an article body. Accepted records include the original page bytes,
extracted text, dates, hashes and basis. No linked assets are fetched.

The numbered files form a SHA-256 chain with a separate head. Keep a trusted tip independently to detect
replacement or rollback of the entire directory. An incomplete chain blocks reads. A poll with no finish
blocks further collection and final screening. Preserve the original evidence and investigate offline. No
automatic repair, fabricated completion, retrospective timestamp or restart of the same poll is permitted.

### What the counts mean

Status and dashboard verify locally and never fetch. During collection they show operational totals only.
After close, re-extract and compare content and metadata. Screen the printed calendar day against receipt in
UTC, full text, permission, at least five configured fuel terms and absence of the target name. The printed
day must fall inside the window and match the receipt day. Report late discovery separately from later receipt.
The first applicable reason is counted once per captured item.

Check the named primary tree at report time, including logs, hidden and ignored files, Desk stores and local
SQLite content. Skip .git and node_modules. A matching identifier, native alias, normalized address or exact
text digest blocks the item. Withhold all members of a duplicate set. An inconclusive scan, including a pending
database journal, cannot clear any candidate. The screen does not cover deleted mentions, other worktrees,
all encodings, paraphrases or human memory. Results can change as the primary tree changes.

No report includes candidate identifiers, excerpts or per-item paths. Reports are local, can contain small
counts and must remain private. Review pending still requires independent topic and prior-use review, a
suitable study protocol with a cutoff and supporting-material rules, and separate authorization for any draw.
The intake has no export to a study or the Desk.

### Prospective review rules

Use only this window. Exclude the previous study pool, preflight URLs, subject company reports and mentions,
duplicates, uncertain exposure and materials with unresolved rights. No earlier cutoff can use later material.
Before any selection an independent reviewer checks the headline or first paragraph for oil, fuels, refining,
or fuel-related tax, policy or trade. Apply the same eligibility rules to supporting material, which must also
be received strictly before the midnight UTC ending the selected item's printed day. Do not infer eligibility
from aggregate totals. This collection does not authorize a draw, model use or republication.
