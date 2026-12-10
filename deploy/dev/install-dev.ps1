# DEV server one-time setup (run once, from an Administrator PowerShell, on the dev machine only).
#  - installs NSSM and the V2PulseDev web service (no worker - dev shares the production database)
#  - opens the dev port in the firewall
#  - installs a GitHub Actions self-hosted runner labelled v2pulse-dev, so pushes to the dev branch
#    deploy here automatically (.github\workflows\deploy-dev.yml). Production's runner is v2pulse-prod.
#
# Get the token: GitHub repo V2-Application/v2-pulse > Settings > Actions > Runners > New self-hosted runner > Windows
#   powershell -ExecutionPolicy Bypass -File D:\project\v2-pulse\deploy\dev\install-dev.ps1 -Token <TOKEN>
param(
    [Parameter(Mandatory = $true)][string]$Token,
    [string]$AppDir = (Resolve-Path "$PSScriptRoot\..\..").Path,
    [string]$ToolsDir = 'D:\project\tools',
    [string]$RunnerDir = 'D:\actions-runner-v2pulse-dev',
    [string]$RepoUrl = 'https://github.com/V2-Application/v2-pulse',
    [int]$Port = 8881
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { throw 'Run this from an Administrator PowerShell.' }
if (-not (Test-Path "$AppDir\env.bat")) { throw "$AppDir\env.bat is missing." }
if (-not (Test-Path "$AppDir\venv\Scripts\python.exe")) { throw "Create the venv first: python -m venv venv; venv\Scripts\pip install -r requirements.txt" }

# --- NSSM ---
$nssm = Join-Path $ToolsDir 'nssm\nssm.exe'
if (-not (Test-Path $nssm)) {
    $tmp = Join-Path $env:TEMP 'nssm-2.24.zip'
    Invoke-WebRequest 'https://nssm.cc/release/nssm-2.24.zip' -OutFile $tmp
    Expand-Archive $tmp -DestinationPath $env:TEMP -Force
    New-Item -ItemType Directory -Force (Split-Path $nssm) | Out-Null
    Copy-Item "$env:TEMP\nssm-2.24\win64\nssm.exe" $nssm
}

# --- V2PulseDev service (web only) ---
New-Item -ItemType Directory -Force "$AppDir\logs" | Out-Null
if (-not (Get-Service V2PulseDev -ErrorAction SilentlyContinue)) {
    & $nssm install V2PulseDev "$AppDir\deploy\dev\run-api-dev.bat"
}
& $nssm set V2PulseDev AppDirectory $AppDir
& $nssm set V2PulseDev DisplayName 'V2Pulse DEV portal'
& $nssm set V2PulseDev AppStdout "$AppDir\logs\api-dev.log"
& $nssm set V2PulseDev AppStderr "$AppDir\logs\api-dev.log"
& $nssm set V2PulseDev AppRotateFiles 1
& $nssm set V2PulseDev AppRotateBytes 10485760
& $nssm set V2PulseDev Start SERVICE_AUTO_START
if (-not (Get-NetFirewallRule -DisplayName "V2Pulse DEV $Port" -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName "V2Pulse DEV $Port" -Direction Inbound -Action Allow -Protocol TCP -LocalPort $Port | Out-Null
}
& $nssm start V2PulseDev

# --- GitHub Actions runner (label v2pulse-dev) ---
New-Item -ItemType Directory -Force $RunnerDir | Out-Null
Set-Location $RunnerDir
if (-not (Test-Path .\config.cmd)) {
    $rel = Invoke-RestMethod https://api.github.com/repos/actions/runner/releases/latest
    $ver = $rel.tag_name.TrimStart('v')
    $zip = "actions-runner-win-x64-$ver.zip"
    Invoke-WebRequest "https://github.com/actions/runner/releases/download/v$ver/$zip" -OutFile $zip
    Expand-Archive $zip -DestinationPath . -Force
    Remove-Item $zip
}
# LocalSystem: needs admin rights to stop/start the NSSM service in update-dev.bat.
.\config.cmd --unattended --replace `
    --url $RepoUrl --token $Token `
    --name "$env:COMPUTERNAME-v2pulse-dev" --labels v2pulse-dev `
    --work _work `
    --runasservice --windowslogonaccount 'NT AUTHORITY\SYSTEM'
if ($LASTEXITCODE -ne 0) { throw "Runner configuration failed ($LASTEXITCODE)." }

Get-Service V2PulseDev, 'actions.runner.*' | Format-Table Name, Status, StartType
Write-Host 'Done. The runner should show as Idle under Settings > Actions > Runners (label v2pulse-dev).'
