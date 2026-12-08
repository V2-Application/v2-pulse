# V2Pulse file permissions (02-Dec-2026, user approved). Run ON THE SERVER (DataCenter 192.168.151.27) in an
# ADMINISTRATOR PowerShell:   powershell -ExecutionPolicy Bypass -File C:\nikhil-project\v2pulse\tools\fix-acl.ps1
#
# Why: D:\ is shared and 'Everyone' had FULL CONTROL over the V2Pulse code, env.bat (database / SMTP / Parivar passwords),
# the live Postgres data folder and the database backups. Anyone on the network could read the passwords, copy the
# database, or change the code (= run their own program on this server as SYSTEM).
#
# After this:
#   code  C:\nikhil-project\v2pulse      Administrators + SYSTEM full; $Developers modify; other users read only
#   secrets  env.bat*, recruitai.txt    Administrators + SYSTEM + $SecretReaders only
#   logs  C:\nikhil-project\v2pulse\logs Administrators + SYSTEM full; $Developers read
#   data  D:\V2PulseData                Administrators + SYSTEM full; Postgres service account modify; nobody else
#
# Undo (restores every permission exactly as it was):  powershell -File C:\nikhil-project\v2pulse\tools\fix-acl.ps1 -Undo
param([switch]$Undo)
$ErrorActionPreference = 'Stop'

# ---- EDIT BEFORE RUNNING: every developer who deploys V2Pulse files over the share (domain\user) ----
$Developers    = @('V2RD\Nikhil.Chhokra')     # add e.g. 'V2RD\<mahesh account>', 'V2RD\<nikhil.vig account>'
$SecretReaders = @('V2RD\Nikhil.Chhokra')     # may read / edit env.bat remotely; everyone else uses RDP
# -----------------------------------------------------------------------------------------------------

$Code   = 'C:\nikhil-project\v2pulse'
$Data   = 'D:\V2PulseData'
$Backup = 'D:\V2PulseData\acl-backup-20261202'
$Admins = '*S-1-5-32-544'   # BUILTIN\Administrators
$System = '*S-1-5-18'       # NT AUTHORITY\SYSTEM
$Users  = '*S-1-5-32-545'   # BUILTIN\Users
$Every  = '*S-1-1-0'        # Everyone

$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this in an Administrator PowerShell.' }

function Run([string[]]$a) { & icacls.exe @a | Out-Host; if ($LASTEXITCODE -ne 0) { throw "icacls failed: $($a -join ' ')" } }

if ($Undo) {
    Run @('D:\Mahesh\Python', '/restore', "$Backup\acl_v2pulse.txt", '/c')
    Run @('D:\', '/restore', "$Backup\acl_v2pulsedata.txt", '/c')
    Write-Host 'Permissions restored.'; exit 0
}

# Postgres service account (pg_ctl register default: NT AUTHORITY\NetworkService)
$pg = (Get-CimInstance Win32_Service -Filter "Name='V2PulseDB'").StartName
if (-not $pg -or $pg -eq 'LocalSystem') { $pgSid = $System } else { $pgSid = $pg }
Write-Host "Postgres service runs as: $pg"
foreach ($s in 'V2Pulse', 'V2PulseWorker') {
    $acc = (Get-CimInstance Win32_Service -Filter "Name='$s'").StartName
    Write-Host "$s runs as: $acc"
    if ($acc -and $acc -ne 'LocalSystem') { $Developers += $acc; $SecretReaders += $acc }   # a named service user keeps access
}

# 1) save the current permissions (undo file) - outside the folders being changed
New-Item -ItemType Directory -Force $Backup | Out-Null
Run @($Code, '/save', "$Backup\acl_v2pulse.txt", '/t', '/c', '/q')
Run @($Data, '/save', "$Backup\acl_v2pulsedata.txt", '/t', '/c', '/q')

# 2) code: stop inheriting the drive's 'Everyone: Full', keep a copy of the rest, then set the intended entries
Run @($Code, '/inheritance:d')
Run @($Code, '/remove:g', $Every, '/t', '/c', '/q')
Run @($Code, '/remove:g', $Users, '/t', '/c', '/q')
Run @($Code, '/grant:r', "${Admins}:(OI)(CI)F", "${System}:(OI)(CI)F", "${Users}:(OI)(CI)RX")
foreach ($d in $Developers) { Run @($Code, '/grant', "${d}:(OI)(CI)M") }

# 3) secrets: only Administrators, SYSTEM and $SecretReaders
$secret = @(Get-ChildItem $Code -Filter 'env.bat*' -File) + @(Get-ChildItem $Code -Filter 'recruitai.txt' -File -ErrorAction SilentlyContinue)
foreach ($f in $secret) {
    Run @($f.FullName, '/inheritance:r', '/grant:r', "${Admins}:F", "${System}:F")
    foreach ($r in $SecretReaders) { Run @($f.FullName, '/grant', "${r}:M") }
}

# 4) logs: no general read (they hold employee codes, IPs, error text)
$logs = Join-Path $Code 'logs'
Run @($logs, '/inheritance:r', '/grant:r', "${Admins}:(OI)(CI)F", "${System}:(OI)(CI)F")
foreach ($d in $Developers) { Run @($logs, '/grant', "${d}:(OI)(CI)RX") }

# 5) data (Postgres files, backups, templates): Administrators, SYSTEM, Postgres service only
Run @($Data, '/inheritance:r', '/grant:r', "${Admins}:(OI)(CI)F", "${System}:(OI)(CI)F", "${pgSid}:(OI)(CI)M")
Run @($Data, '/remove:g', $Every, $Users, '/t', '/c', '/q')

Write-Host ''
Write-Host 'Done. Now restart V2Pulse (deploy\update.bat) and check it opens. If anything breaks: this script with -Undo.'
Write-Host 'Still to do by IT: the share "D" exposes the whole drive - limit it to the developers (Server Manager > Shares).'
