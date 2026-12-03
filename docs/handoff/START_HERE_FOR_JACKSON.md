# ICT Project B — WP4 handoff for Jackson

**Source snapshot:** `29_10_2026_ICT_Project_B_Final_Folder.zip` (29 October 2026).  
**Prepared:** 1 November 2026.  
**Request:** Make **WP4 only** capable of understanding future WP2 Scenario Forge inputs; **do not connect or integrate WP2 yet**.

## Which file should I open?

- `01_COMPLETE_PROJECT_29OCT_WP4_READY.zip` — **full project** using the 29 October snapshot with WP4 changes already applied. Best for reviewing in a separate VS Code folder. **Do not overwrite newer work with this ZIP.**
- `02_WP4_CHANGED_FILES_ONLY.zip` — **just seven WP4 files** (3 changed, 4 added). Best for merging into a current project after reviewing.
- `03_WP4_CHANGES_FROM_29OCT.patch` — exact source-code changes relative to the 29 October snapshot. Best for review / `git apply` if your working tree still matches the snapshot.
- `04_ORIGINAL_29OCT_REFERENCE.zip` — the **unchanged** 29 October code; provided so you can compare exactly what changed.
- `HOW_TO_APPLY_AND_TEST.md` — careful installation, test and review walkthrough.
- `OPEN_ISSUES_AND_NEXT_STEPS.md` — what is and is not working, and what WP2 / WP3 must provide.
- `CHANGE_SUMMARY.csv` — exact added/modified path inventory.

## What was changed?

**Modified WP4 files:** `wp4/__main__.py`, `wp4/config.py`, `wp4/world.py`.

**Added WP4 files:** `wp4/wp2_compat.py`, `wp4/tests/test_wp2_compat.py`, `wp4/WP2_COMPATIBILITY_NOTES.md`, `wp4/WP4_29_OCT_HANDOFF.md`.

**No other project files changed**, based on a byte-for-byte comparison of both archives (664 existing paths checked, 4 additions). The existing website, Model Tester, WP3 exports and saved demo records were not changed by this patch.

## Why these changes?

- Translate final WP2-style virtual scenario content (`filesystem`, `datasets`, supported web fixtures) into WP4's in-memory tool world.
- Recognise specified WP2 tool names such as `read_file` and `access_url` without creating real host-side actions.
- Check missing/unsafe assets and unsupported cases rather than silently treating them as valid experiments.
- Support *optional* `--wp2-format` for a **future, manually approved CLI test**. Existing WP4 scenario loading stays as it was by default.
- Keep raw WP2 content separate: **no WP2 files, apps, dashboards, automatic uploads or website wiring are bundled or connected**.

## What to do first

1. Check whether your actual working repository contains changes **after 29 October**.
2. Review `03_WP4_CHANGES_FROM_29OCT.patch` or compare the WP4-only files before merging.
3. Apply on a **backup/feature branch**, not directly over your latest code.
4. Install project dependencies in a local Python virtual environment.
5. Run the offline verification shown in `HOW_TO_APPLY_AND_TEST.md`; only then consider a small model experiment with permission.

**Verification in this handoff environment:** Python compilation passed. All **11 dedicated WP2 compatibility tests passed**. A broader targeted run gave **66 passed and 8 test errors caused by unavailable Flask/OpenAI/Google GenAI dependencies in this container**; these tests need running on the fully installed machine. The patch itself passes `git apply --check` against the original 29 October code. **No real AI calls, final suite validation, or WP3 metric scoring were performed.**

**Do not claim this as completed WP2 integration or final client evidence.**
