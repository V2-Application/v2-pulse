# Run ON the V2Pulse server: creates RETAIL PLANNING > LAYOUT > 3 sub-folders in Retail Operations reports.
$root = Split-Path -Parent $PSScriptRoot

# read every "set NAME=value" from env.bat, then expand %NAME% references
$vars = @{}
foreach ($line in Get-Content "$root\env.bat") {
    if ($line -match '^\s*set\s+([^=]+)=(.*)$') { $vars[$Matches[1].Trim()] = $Matches[2].Trim() }
}
function Expand-EnvBat([string]$s) {
    for ($i = 0; $i -lt 5; $i++) {
        $s = [regex]::Replace($s, '%([^%]+)%', { param($m) if ($vars.ContainsKey($m.Groups[1].Value)) { $vars[$m.Groups[1].Value] } else { $m.Value } })
    }
    $s
}
$url = Expand-EnvBat $vars['PULSE_DATABASE_OWNER_URL']
if ($url -match '%') { Write-Host "Could not expand all variables in PULSE_DATABASE_OWNER_URL" -ForegroundColor Red; exit 1 }

& "$root\pgsql\bin\psql.exe" -v ON_ERROR_STOP=1 -f "$root\deploy\add_layout_folders.sql" -d $url
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED (exit $LASTEXITCODE)" -ForegroundColor Red } else { Write-Host "Done - refresh the Report library page." -ForegroundColor Green }
