$log = 'C:\nikhil-project\v2pulse\logs\watchdog.log'
function Up { try { (Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8881/' -TimeoutSec 15).StatusCode -lt 500 } catch { $_.Exception.Response -ne $null } }
if (-not (Up)) {
    Start-Sleep 20
    if (-not (Up)) {
        "$(Get-Date -Format s) V2Pulse not answering on 8881: restarting" | Add-Content $log
        Stop-Service V2Pulse -Force -ErrorAction SilentlyContinue
        Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'pulse' -and $_.CommandLine -match 'uvicorn' } |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        Start-Sleep 5
        Start-Service V2Pulse
    }
}