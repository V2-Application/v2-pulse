---
name: feedback-no-rebuild-unless-asked
description: "Never start / request an explorer Rebuild (ST-ART, ST-MJ, vertical) or anything that triggers one unless the user explicitly says so"
metadata:
  type: feedback
  modified: 2026-11-10T08:22:56.912Z
---

10-Nov-2026 user: "do not rebuild until I will say". Do not trigger ST-ARTICLE / ST-MJ / vertical explorer rebuilds (Rebuild button, build() calls, meta inserts, wake keys) on my own - not for testing, not after deploys.

**Why:** rebuilds cost Snowflake warehouse time and an update.bat restart mid-build left build 804 hanging (cancelled + marked FAILED on request).
**How to apply:** if a change needs a fresh build, say so and wait for the user's go. The scheduled morning builds are the system's own and not mine to start or stop. Before telling the user to run update.bat, check *_META for a BUILDING row. Related: [[st-art-stored-src-table]].
