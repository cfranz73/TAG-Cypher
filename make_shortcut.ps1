# Creates a "TAG Cypher" shortcut on the desktop (points at dist\TAGCypher.exe, or the .bat launcher if not built yet).
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$exe = Join-Path $root "dist\TAGCypher.exe"
if (-not (Test-Path $exe)) { $exe = Join-Path $root "Run TAG Cypher.bat" }
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "TAG Cypher.lnk"))
$lnk.TargetPath = $exe
$lnk.WorkingDirectory = $root
$lnk.IconLocation = (Join-Path $root "tag_cypher.ico")
$lnk.Save()
Write-Host "Shortcut created for $exe"
