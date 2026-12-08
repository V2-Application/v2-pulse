# V2Pulse report grids: (1) the grid scrolls inside its card with a fixed header, (2) an "HL" cell opens the row's link.
#   powershell -ExecutionPolicy Bypass -File patch_frontend_grid.ps1        (no restart needed; refresh the browser with Ctrl+F5)
# (2026-10-22: also adds pulse-freeze.js, the 'Freeze columns up to' box above every report grid.)
# What it changes (all backed up first to deploy\backup-frontend-<date>, and safe to re-run):
#   - adds  static\assets\pulse-grid.css  and one <link> line in static\index.html   (the scroll + fixed header)
#   - patches the report-viewer chunk (static\assets\Library-*.js, the one the live app loads) in TWO places:
#       * columns whose name starts with "_" are not shown (a hidden helper column, here "_link")
#       * a cell whose value is exactly HL and whose row has a _link becomes a link to it (in-app route, or http / file address)
#     It refuses to touch the file unless both places match exactly once, so it cannot half-apply.
# NOTE: this edits the BUILT front end. A later front-end build deployed from the source repo will overwrite the JS part; the same two
# changes belong in the repo's report-viewer component (see the notes in the reply), the CSS file and link line are not overwritten.
param([string]$StaticRoot = '\\192.168.151.27\Python\v2pulse\pulse\static', [string]$BackupRoot = '\\192.168.151.27\Python\v2pulse\deploy')
$ErrorActionPreference = 'Stop'
$static = $StaticRoot
$src    = Split-Path -Parent $MyInvocation.MyCommand.Path
$bk     = "$BackupRoot\backup-frontend-$(Get-Date -Format yyyyMMdd-HHmm)"
$utf8   = New-Object Text.UTF8Encoding($false)
New-Item -ItemType Directory -Force $bk | Out-Null

# ---- 1. scroll + fixed header (CSS) and "Freeze columns" (JS) ---------------------------------------------------------------------
Copy-Item "$src\pulse-grid.css" "$static\assets\pulse-grid.css" -Force
Copy-Item "$src\pulse-freeze.js" "$static\assets\pulse-freeze.js" -Force
$html = [IO.File]::ReadAllText("$static\index.html")
$tags = ''
if ($html -notmatch 'pulse-grid\.css')   { $tags += '    <link rel="stylesheet" href="/assets/pulse-grid.css">' + "`n" }
if ($html -notmatch 'pulse-freeze\.js')  { $tags += '    <script defer src="/assets/pulse-freeze.js"></script>' + "`n" }
if ($tags) {
    Copy-Item "$static\index.html" "$bk\index.html" -Force
    $nl = if ($html.Contains("`r`n")) { "`r`n" } else { "`n" }
    $html = $html.Replace('</head>', ($tags -replace "`n", $nl) + '  </head>')
    [IO.File]::WriteAllText("$static\index.html", $html, $utf8)
    Write-Host 'index.html: added the pulse-grid.css / pulse-freeze.js links'
} else { Write-Host 'index.html: already links pulse-grid.css and pulse-freeze.js' }

# ---- 2. HL link + hidden helper column (the report-viewer chunk the live app loads) ----------------------------------------------
$m = [regex]::Match($html, 'assets/(index-[A-Za-z0-9_-]+\.js)')
if (-not $m.Success) { throw 'could not find the entry script in index.html' }
$entry = [IO.File]::ReadAllText("$static\assets\$($m.Groups[1].Value)")
$lib = [regex]::Match($entry, 'Library-[A-Za-z0-9_-]+\.js')
if (-not $lib.Success) { throw 'could not find the Library chunk referenced by the entry script' }
$libPath = "$static\assets\$($lib.Value)"
$js = [IO.File]::ReadAllText($libPath)
if ($js.Contains('a._link')) { Write-Host "$($lib.Value): already patched"; return }

$a1Old = 'c=(z=i==null?void 0:i.columns)!=null&&z.length?i.columns:d[0]?Object.keys(d[0]).map(a=>({name:a,type:typeof d[0][a]=="number"?"number":"text"})):[],V='
$a1New = 'c=((z=i==null?void 0:i.columns)!=null&&z.length?i.columns:d[0]?Object.keys(d[0]).map(a=>({name:a,type:typeof d[0][a]=="number"?"number":"text"})):[]).filter(a=>!String(a.name).startsWith("_")),V='
$dash  = [string][char]0x2014
$a2Old = 'children:typeof y=="number"?q(y,Number.isInteger(y)?0:2):y==null?"' + $dash + '":String(y)}'
$a2New = 'children:typeof y=="number"?q(y,Number.isInteger(y)?0:2):y==null?"' + $dash + '":y==="HL"&&a._link?(/^(https?|file):/i.test(a._link)?e.jsx("a",{href:a._link,target:"_blank",rel:"noopener noreferrer",style:{fontWeight:600},title:"Open the report folder",children:"HL"}):e.jsx(j,{to:a._link,style:{fontWeight:600},title:"Open the report folder",children:"HL"})):String(y)}'

foreach ($pair in @(@('columns', $a1Old), @('cell', $a2Old))) {
    $n = [regex]::Matches($js, [regex]::Escape($pair[1])).Count
    if ($n -ne 1) { throw "the '$($pair[0])' anchor was found $n times in $($lib.Value) (need exactly 1): the front end was rebuilt. Nothing was changed." }
}
Copy-Item $libPath "$bk\$($lib.Value)" -Force
$js = $js.Replace($a1Old, $a1New).Replace($a2Old, $a2New)
[IO.File]::WriteAllText($libPath, $js, $utf8)
Write-Host "$($lib.Value): patched (backup: $bk)"
Write-Host 'Done. Refresh the browser with Ctrl+F5.'
