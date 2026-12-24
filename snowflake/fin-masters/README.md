# Finance masters → Snowflake → V2Pulse

Finance keeps its masters as Excel files in `\\file\04-DEPARTMENT\01-FINANCE\08. MASTERS`. Its index is `Masters-finance.xlsx`, with sheets REV / EXP / Commercial / TAX. This folder takes those masters into V2Pulse.

| File | What it does |
|---|---|
| `fin_masters_spec.py` | One entry per master: source file, sheet(s), header row, columns (letter → column, type, label), filters, V2Pulse areas. **Edit this to add or change a master.** |
| `fin_masters_gold.py` | Loader. Reads each file and **masks** bank account and card numbers, phones, e-mail and PAN (before anything leaves the PC). Loads `GOLD.FIN_MST_<KEY>` through a staging table plus a swap, and (re)creates `PULSE.V_FIN_MST_<KEY>`, granted to PULSE_SVC_ROLE. |
| `run_fin_masters.cmd` | Wrapper for the scheduled task **Finance Masters to Snowflake** (09:30 and 18:30), which runs on Dhyanu's PC from `Desktop\New folder\FIN_MASTERS`. Logs go to `logs\`. |
| `gen_migration.py` | Writes a new migration (`--out db/migrations/00NN_<name>.sql`; never rewrite an applied one): one dataset and one library report per master, linked once, directly in the top folder 00-MASTERS (no area folders), and in 00-ALL FINANCE REPORTS. `--nav-only` writes only the links (0055). 0054 first filed the masters in FINANCE > area > MASTER; 0055 moved them to 00-MASTERS (with area folders), added 00-PROJECT, and archived the MASTER / PROJECT folders inside the areas; 0056 removed the area folders inside 00-MASTERS / 00-PROJECT. |

Loader rules:
- A master whose file has not changed since its last good load is skipped.
- An empty file, or one with fewer than half the rows now loaded, is **not** loaded. The old rows stay, and `GOLD.FIN_MST_LOAD_LOG` says why. `--force` overrides this.
- One bad file does not stop the others.

Run it by hand:

```
python fin_masters_gold.py [--only GL,BANK] [--force] [--dry-run]
```

It logs in as DHYANU_SVC / PROGRAMMER_DEV_ROLE through `sf_admin.py`, using the key file; there is no password here.

Not loaded yet:
- **Empty in finance's folder:** MOP, SCRAP, AMC, DEP, EMP, BANKING & FINANCE. (ELECTRICITY added 24-Dec from EXPENDITURE\ELECTRICITY_MASTER.xlsx, migration 0056.)
- **No file yet:** TAX AUTHORITY / FORUM, DEPARTMENTAL OFFICER, ASSESSMENT & SCRUTINY, NOTICES & CORRESPONDENCE.

To add one: add it to the spec, run the loader with `--only KEY`, write a new migration with `gen_migration.py --out db/migrations/00NN_<name>.sql --only KEY`, and open a PR into dev.
