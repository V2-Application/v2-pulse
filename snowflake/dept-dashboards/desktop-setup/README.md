# Move the dept-dashboard copier to the office desktop

The copier reads the department Excel dashboards from the office share and loads them into Snowflake
(`BRONZE.DEPT_DASHBOARD_RAW` / `DEPT_DASHBOARD_FILES`) at 10:00 and 18:30 as the service login `DEPTDASH_SVC`.
It needs a Windows PC that is always on and always on the office network, so it belongs on the desktop, not a laptop.

**Only one machine may run it.** If two machines start at 10:00, both load the same files (duplicates).
The laptop's task is switched off in step 3, before the desktop's task is created in step 4.

## Before you start (on the desktop)

- Windows **Power settings > Sleep: Never** (plugged in). A sleeping PC misses its runs.
- Office network on a **cable**, if possible; **no VPN** running (a VPN hides the share).
- In Explorer, open `\\file\02-RETAIL SUPPORT\00-DEPARTMENT\31-NSO-PRE` and `\\BD\Business Development`.
  Both open? Good. Otherwise ask IT for read access to the 6 folders for the desktop's Windows login
  (the list is at the top of `setup_desktop.ps1`).
- Get this repo on the desktop (`git clone` / `git pull` of `dev`), or copy the folder `snowflake\dept-dashboards`.

## Step 1 - Prepare (desktop, ~10 minutes)

Open PowerShell in `snowflake\dept-dashboards\desktop-setup` and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_desktop.ps1
```

It checks the 6 share folders, installs Python 3.12 if missing (winget) and the 4 packages, copies the copier to
`%USERPROFILE%\v2jobs\dept_dashboards`, makes **this desktop's own login key** in `%USERPROFILE%\.snowflake`
(readable only by you) and reads one test file. At the end it prints one line:

```
<DESKTOP-NAME>  MIIBIjANBgkqh...      <- the PUBLIC key
```

## Step 2 - Send the public key

Send that line to the data team. The public key is safe to share; the private key never leaves the desktop.

## Step 3 - Data team (Snowflake + laptop)

- Add the key as the user's second key (the laptop keeps the first one until the move is confirmed):
  `alter user DEPTDASH_SVC set rsa_public_key_2 = '<the key>';`
- Switch off the laptop's task: `Disable-ScheduledTask -TaskName 'Dept Dashboards to Snowflake'` (on the laptop).
- Reply OK.

## Step 4 - Finish (desktop, ~2 minutes)

```powershell
powershell -ExecutionPolicy Bypass -File .\setup_desktop.ps1 -Step Finish
```

It tests the Snowflake login with the new key, then creates the task **Dept Dashboards to Snowflake**
(10:00 and 18:30 daily). Windows asks for **your own Windows password** once, so the task can run while nobody is
logged in; type it yourself into that box.

## Afterwards

- Log: `%USERPROFILE%\v2jobs\dept_dashboards\sync_log.txt` (one `=====` line per run, `DONE ...` at the end).
- Check after the first 10:00 run; then the laptop's key can be removed: `alter user DEPTDASH_SVC unset rsa_public_key;`
- New dashboard files or folders: edit `MASTER.xlsx` in the run folder (department, path).
- Changed your Windows password? Run step 4 again (it re-saves the task with the new password).
