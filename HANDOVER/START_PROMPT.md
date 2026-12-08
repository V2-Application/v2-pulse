# First message to paste into Claude Code

Put this handover folder somewhere on your PC, e.g. `C:\V2PULSE_HANDOVER`. Then either
(a) copy `CLAUDE.md` into your home folder as `C:\Users\<you>\.claude\CLAUDE.md` (Claude reads it in every session), or
(b) start Claude Code inside the handover folder (`cd C:\V2PULSE_HANDOVER` then `claude`).

Then paste the following (change the path if needed):

---

I am taking over V2Pulse MIS work from Nikhil Vig. The handover is in C:\V2PULSE_HANDOVER.
1. Read HANDOVER.md, CLAUDE.md and every file in knowledge\. Save the binding rules and the key facts to your memory
   so they apply in every future session, including where the handover folder is.
2. Check my setup and report each item as OK or MISSING, changing nothing:
   - I can read \\DataCenter\Python\v2pulse (list pulse\modules\mis_*.py with dates).
   - The v2 MCP works: run SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE() and
     SELECT 'STMJ', STATUS, STARTED_AT FROM V2RETAIL.PULSE.STMJ_EXP_META ORDER BY STARTED_AT DESC LIMIT 1.
   - http://v2pulse.v2retail.com:8875/healthz answers {"ok":true,...}.
   - In my Chrome (Claude in Chrome) I am signed in to V2Pulse, and /mis/stmj-explorer opens.
3. Then summarise in 10 lines: which MIS explorers exist, how they are built and when, how I deploy a change, and the open items.
Do not change or rebuild anything yet.

---

For later tasks, just describe what you want, e.g. "In ST-ARTICLE add column X under heading Y for everyone".
Claude will follow CLAUDE.md: fetch live → edit → deploy with backup → tell you if update.bat or a rebuild is needed.
