<#
Sets up the department-dashboard copier ("Dept Dashboards to Snowflake") on an office desktop.
Run it on the desktop, in PowerShell, from this folder. Two steps:

  .\setup_desktop.ps1                 PREPARE: checks the share, installs Python packages, copies the copier,
                                      makes this desktop's own login key and prints its PUBLIC key.
                                      -> send the public key to the data team; they add it to DEPTDASH_SVC
                                         and switch off the laptop's task (only one machine may run the job).
  .\setup_desktop.ps1 -Step Finish    FINISH: tests the Snowflake login and creates the scheduled task
                                      (10:00 and 18:30 daily, runs even when nobody is logged in;
                                      Windows asks for your own password once).

The private key never leaves this desktop and is never printed. Safe to run again.
#>
param(
    [ValidateSet("Prepare", "Finish")][string]$Step = "Prepare",
    [string]$RunDir = (Join-Path $env:USERPROFILE "v2jobs\dept_dashboards"),   # change only for testing
    [string]$KeyDir = (Join-Path $env:USERPROFILE ".snowflake")                 # sf_connect.py reads the key from here
)
$ErrorActionPreference = "Stop"

$Src     = Split-Path -Parent $PSScriptRoot                      # ...\snowflake\dept-dashboards
$KeyFile = Join-Path $KeyDir "deptdash_svc_rsa.p8"
$PubFile = Join-Path $KeyDir "deptdash_svc_rsa.pub"
$TaskName = "Dept Dashboards to Snowflake"
$Shares = @(
    "\\file\02-RETAIL SUPPORT\00-DEPARTMENT\31-NSO-PRE",
    "\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\00 - PROJECT (SURINDER)",
    "\\file\02-RETAIL SUPPORT\00-DEPARTMENT\03-PROJECTS- ADMIN\05-DEPARTMENT\01 - ADMIN (ANUJ)",
    "\\file\02-RETAIL SUPPORT\00-DEPARTMENT\04-PROJECT PLANNING",
    "\\file\AUDIT\LOSS PRIVINTION DATA FOR THE SNOW FLAK\MASTER",
    "\\BD\Business Development",
    "\\10.200.0.10\dc kolkata\02-RETAIL- OPERATION\05- CLA\02-REPORTS\01-DAILY\10- VENDOR GRT",   # 22-Dec-2026: VENDOR GRT reports (PO COMT)
    "\\10.100.102.3\dc\02-SHED-C\01-RETAIL-OPERATION\05- CLA\02-REPORTS\01-DAILY\04-VENDOR GRT"   # 22-Dec-2026: VENDOR GRT, DC SHED-C
)
$Packages = @("openpyxl==3.1.5", "pyxlsb==1.0.10", "snowflake-connector-python==5.4.0", "cryptography==51.0.1")

function Write-Ok($m)   { Write-Host "  OK    $m" -ForegroundColor Green }
function Write-Fail($m) { Write-Host "  FAIL  $m" -ForegroundColor Red }

function Test-Shares {
    Write-Host "1. Share folders"
    $bad = 0
    foreach ($s in $Shares) { if (Test-Path -LiteralPath $s) { Write-Ok $s } else { Write-Fail $s; $bad++ } }
    if ($bad) { throw "$bad share folder(s) do not open from this desktop. Ask IT for read access for this login, then run again." }
}

function Find-Python {
    foreach ($cand in @(@("py", "-3"), @("python"))) {
        try {
            $exe = & $cand[0] $cand[1..9] -c "import sys; print(sys.executable if sys.version_info >= (3, 10) else '')" 2>$null
            if ($exe -and (Test-Path -LiteralPath $exe.Trim())) { return $exe.Trim() }
        } catch { }
    }
    return $null
}

function Get-Python {
    Write-Host "2. Python"
    $py = Find-Python
    if (-not $py) {
        Write-Host "  Python 3.10+ not found; installing Python 3.12 for this user with winget (it may ask you to accept its terms)..."
        winget install -e --id Python.Python.3.12 --scope user
        $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
        $py = Find-Python
        if (-not $py) { throw "Python install did not work. Install Python 3.12 from python.org (tick 'Add to PATH'), then run again." }
    }
    Write-Ok $py
    & $py -m pip install --quiet --disable-pip-version-check $Packages
    if ($LASTEXITCODE) { throw "pip install failed (see above)." }
    Write-Ok ("packages: " + ($Packages -join ", "))
    return $py
}

function Copy-Copier($py) {
    Write-Host "3. Copier files -> $RunDir"
    New-Item -ItemType Directory -Force -Path $RunDir | Out-Null
    foreach ($f in @("sync_dept_dashboards.py", "sf_connect.py", "run_sync.cmd", "MASTER.xlsx")) {
        Copy-Item -LiteralPath (Join-Path $Src $f) -Destination $RunDir -Force
        Write-Ok $f
    }
    Set-Content -LiteralPath (Join-Path $RunDir "python_path.txt") -Value $py -Encoding Ascii -NoNewline
    Write-Ok "python_path.txt"
}

function New-LoginKey($py) {
    Write-Host "4. Login key for DEPTDASH_SVC (this desktop's own)"
    New-Item -ItemType Directory -Force -Path $KeyDir | Out-Null
    if (Test-Path -LiteralPath $KeyFile) {
        Write-Ok "key already exists, kept: $KeyFile"
    } else {
        $gen = @'
import sys
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
open(sys.argv[1], "wb").write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
open(sys.argv[2], "wb").write(k.public_key().public_bytes(serialization.Encoding.PEM,
                                                          serialization.PublicFormat.SubjectPublicKeyInfo))
'@
        $tmp = Join-Path $env:TEMP "deptdash_keygen.py"
        Set-Content -LiteralPath $tmp -Value $gen -Encoding Ascii
        & $py $tmp $KeyFile $PubFile
        Remove-Item -LiteralPath $tmp -Force
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $KeyFile)) { throw "key generation failed." }
        icacls $KeyFile /inheritance:r /grant:r "$($env:USERNAME):(R,W)" | Out-Null   # only this Windows user can read it
        Write-Ok "made $KeyFile (readable by $env:USERNAME only)"
    }
    $body = (Get-Content -LiteralPath $PubFile | Where-Object { $_ -notmatch "-----" }) -join ""
    Write-Host ""
    Write-Host "  PUBLIC key (safe to share) - send this one line to the data team:" -ForegroundColor Yellow
    Write-Host "  $env:COMPUTERNAME  $body"
    Write-Host ""
}

function Test-Read($py) {
    Write-Host "5. Read test (one small NSO file, nothing sent to Snowflake)"
    $code = "import sys; sys.path.insert(0, r'$RunDir'); import sync_dept_dashboards as s; from pathlib import Path; " +
            "p = Path(r'\\file\02-RETAIL SUPPORT\00-DEPARTMENT\31-NSO-PRE\00-DASHBOARD\STORE.xlsx'); " +
            "print(sum(1 for _ in s.rows_of(p)), 'rows read')"
    $out = & $py -W ignore -c $code
    if ($LASTEXITCODE) { throw "read test failed (see above)." }
    Write-Ok $out
}

function Test-Login($py) {
    Write-Host "1. Snowflake login as DEPTDASH_SVC with this desktop's key"
    $code = "import sys; sys.path.insert(0, r'$RunDir'); from sf_connect import get_connection; " +
            "c = get_connection(); cur = c.cursor(); cur.execute('select current_user(), current_role()'); " +
            "print(*cur.fetchone()); c.close()"
    $out = & $py -W ignore -c $code
    if ($LASTEXITCODE) { throw "login failed. Has the data team added this desktop's public key yet?" }
    Write-Ok $out
}

function Register-CopierTask {
    Write-Host "2. Scheduled task '$TaskName' (10:00 and 18:30 daily)"
    $cred = Get-Credential -UserName "$env:USERDOMAIN\$env:USERNAME" -Message "Your own Windows password, so the task can run when nobody is logged in"
    $action   = New-ScheduledTaskAction -Execute (Join-Path $RunDir "run_sync.cmd") -WorkingDirectory $RunDir
    $triggers = @((New-ScheduledTaskTrigger -Daily -At "10:00"), (New-ScheduledTaskTrigger -Daily -At "18:30"))
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
                  -ExecutionTimeLimit (New-TimeSpan -Hours 3) -MultipleInstances IgnoreNew
    Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $triggers -Settings $settings -Force `
        -User $cred.UserName -Password $cred.GetNetworkCredential().Password -RunLevel Limited `
        -Description "Copies department dashboard Excel files from the office share to Snowflake (BRONZE.DEPT_DASHBOARD_RAW) as DEPTDASH_SVC. Skips when the share is not reachable." | Out-Null
    $info = Get-ScheduledTask -TaskName $TaskName | Get-ScheduledTaskInfo
    Write-Ok "next run: $($info.NextRunTime)"
}

if ($Step -eq "Prepare") {
    Test-Shares
    $py = Get-Python
    Copy-Copier $py
    New-LoginKey $py
    Test-Read $py
    Write-Host "PREPARE done. Send the PUBLIC key line above to the data team, wait for their OK, then run:" -ForegroundColor Cyan
    Write-Host "  .\setup_desktop.ps1 -Step Finish"
} else {
    $py = (Get-Content -LiteralPath (Join-Path $RunDir "python_path.txt") -Raw).Trim()
    Test-Login $py
    Register-CopierTask
    Write-Host "FINISH done. The copier now runs here at 10:00 and 18:30. Log: $RunDir\sync_log.txt" -ForegroundColor Cyan
}
