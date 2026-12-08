# One-time setup: installs a GitHub Actions self-hosted runner on this server as a Windows service,
# so pushes to main deploy automatically (.github\workflows\deploy-production.yml).
#
# 1. On GitHub: repo V2-Application/v2-pulse > Settings > Actions > Runners > New self-hosted runner > Windows.
#    Copy the token shown after "--token" (valid for 1 hour).
# 2. In an Administrator PowerShell on this server:
#    powershell -ExecutionPolicy Bypass -File C:\nikhil-project\v2pulse\deploy\install-runner.ps1 -Token <TOKEN>
param(
    [Parameter(Mandatory = $true)][string]$Token,
    [string]$RunnerDir = 'D:\actions-runner-v2pulse',
    [string]$RepoUrl = 'https://github.com/V2-Application/v2-pulse'
)
$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $admin) { throw 'Run this from an Administrator PowerShell.' }

New-Item -ItemType Directory -Force $RunnerDir | Out-Null
Set-Location $RunnerDir

if (-not (Test-Path .\config.cmd)) {
    $rel = Invoke-RestMethod https://api.github.com/repos/actions/runner/releases/latest
    $ver = $rel.tag_name.TrimStart('v')
    $zip = "actions-runner-win-x64-$ver.zip"
    Write-Host "Downloading runner $ver ..."
    Invoke-WebRequest "https://github.com/actions/runner/releases/download/v$ver/$zip" -OutFile $zip
    Expand-Archive $zip -DestinationPath . -Force
    Remove-Item $zip
}

# Runs as LocalSystem: it needs admin rights to stop/start the NSSM services in update.bat.
.\config.cmd --unattended --replace `
    --url $RepoUrl --token $Token `
    --name "$env:COMPUTERNAME-v2pulse-prod" --labels v2pulse-prod `
    --work _work `
    --runasservice --windowslogonaccount 'NT AUTHORITY\SYSTEM'
if ($LASTEXITCODE -ne 0) { throw "Runner configuration failed ($LASTEXITCODE)." }

Get-Service 'actions.runner.*' | Format-Table Name, Status, StartType
Write-Host 'Done. The runner should now show as Idle under Settings > Actions > Runners.'
