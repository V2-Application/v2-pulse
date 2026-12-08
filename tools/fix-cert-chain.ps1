# Fix "Not secure" on https://v2pulse.v2retail.com (02-Dec-2026). Run ON THE SERVER in an ADMINISTRATOR PowerShell:
#     powershell -ExecutionPolicy Bypass -File C:\nikhil-project\v2pulse\tools\fix-cert-chain.ps1
#
# Why: the *.v2retail.com certificate (renewed Jun-2026) is issued under GoDaddy's NEW root "GoDaddy TLS Root CA - R1".
# Chrome / Edge and older PCs do not trust that root yet, so they show "Not secure". GoDaddy's fix: the server must also
# send the "R1 cross-signed by G2" certificate, so browsers can reach the old, trusted "Go Daddy Root CA - G2".
# This installs GoDaddy's IIS intermediate bundle (DV, R1 + G2 cross) into the machine's Intermediate store and
# restarts IIS. If the server still sends the R1-only chain afterwards, run again with -PreferG2 (moves the R1 root out
# of this server's Trusted Root store into a backup file, so Windows builds the G2 path; the R1 root can be put back
# with -Undo). This only affects which chain IIS sends; it changes nothing in V2Pulse.
param([switch]$PreferG2, [switch]$Deep, [switch]$Undo)
$ErrorActionPreference = 'Stop'
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
if (-not $me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Run this in an Administrator PowerShell.' }

$work = 'D:\V2PulseData\cert-fix-20261202'
New-Item -ItemType Directory -Force $work | Out-Null
$r1Thumb = $null

if ($Undo) {
    Get-ChildItem $work -Filter 'r1-root-*.cer' | ForEach-Object { Import-Certificate -FilePath $_.FullName -CertStoreLocation Cert:\LocalMachine\Root | Out-Null; "restored R1 root " + $_.Name }
    iisreset /restart; exit 0
}

# 1) GoDaddy's own IIS intermediate bundle for DV certificates on the R1 -> G2 path
$p7b = Join-Path $work 'gd_dv-r1-g2_iis_intermediates.p7b'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest 'https://certs.godaddy.com/repository/gd_dv-r1-g2_iis_intermediates.p7b' -OutFile $p7b -UseBasicParsing
$col = New-Object Security.Cryptography.X509Certificates.X509Certificate2Collection
$col.Import($p7b)
"Bundle contains:"; $col | ForEach-Object { "  " + $_.Subject + "   issued by " + $_.Issuer }
# intermediates (incl. the R1-by-G2 cross certificate) -> Intermediate store; nothing self-signed goes anywhere
$store = New-Object Security.Cryptography.X509Certificates.X509Store('CA', 'LocalMachine'); $store.Open('ReadWrite')
foreach ($c in $col) { if ($c.Subject -ne $c.Issuer) { $store.Add($c); "  + Intermediate store: " + $c.Subject + " <- " + $c.Issuer } }
$store.Close()

# 2) optional: make Windows prefer the G2 path by moving the R1 self-signed root out of Trusted Root (backed up)
if ($PreferG2) {
    Get-ChildItem Cert:\LocalMachine\Root | Where-Object { $_.Subject -like '*GoDaddy TLS Root CA - R1*' } | ForEach-Object {
        $f = Join-Path $work ('r1-root-' + $_.Thumbprint + '.cer')
        Export-Certificate -Cert $_ -FilePath $f | Out-Null
        Remove-Item $_.PSPath
        "moved R1 root out of Trusted Root (backup $f)"
    }
}

# 3) optional (02-Dec-2026, after -PreferG2 alone did not change the chain): Windows' automatic root updates keep a
#    second copy of the R1 root in the "Third-Party Root" store (AuthRoot), and HTTP.sys caches the chain it built at
#    start-up; iisreset does not restart HTTP.sys. -Deep moves that copy out too (backed up) and restarts HTTP.sys + IIS.
if ($Deep) {
    foreach ($sn in 'AuthRoot', 'Root') {
        $st = New-Object Security.Cryptography.X509Certificates.X509Store($sn, 'LocalMachine'); $st.Open('ReadWrite')
        foreach ($c in @($st.Certificates | Where-Object { $_.Subject -like '*GoDaddy TLS Root CA - R1*' -and $_.Subject -eq $_.Issuer })) {
            $f = Join-Path $work ("r1-root-$sn-" + $c.Thumbprint + '.cer')
            [IO.File]::WriteAllBytes($f, $c.Export('Cert'))
            $st.Remove($c); "moved R1 root out of $sn (backup $f)"
        }
        $st.Close()
    }
    certutil -urlcache * delete | Out-Null
    'Restarting HTTP.sys and IIS (all IIS sites pause ~10-20 s) ...'
    $wasRunning = @(Get-Service | Where-Object { $_.Status -eq 'Running' } | Select-Object -ExpandProperty Name)
    net stop http /y
    net start http
    # start again every service that was running before (W3SVC, WAS and anything else that sits on HTTP.sys)
    Get-Service | Where-Object { $_.Status -ne 'Running' -and $wasRunning -contains $_.Name } | ForEach-Object {
        try { Start-Service $_.Name -ErrorAction Stop; "  started " + $_.Name } catch { "  COULD NOT START " + $_.Name + " - start it by hand" }
    }
    Write-Host 'Done. Tell Claude "deep ran".'
    exit 0
}

iisreset /restart
Write-Host ''
Write-Host 'Done. Tell Claude "cert script ran" - it will check the chain the server now sends from outside.'
