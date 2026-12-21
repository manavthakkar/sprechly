# Check a built installer the way a learner uses it: install, start, start again,
# update, uninstall, reinstall. Run it on a disposable Windows (a VM), after build.ps1:
#   powershell -ExecutionPolicy Bypass -File packaging\windows\smoke-test.ps1
# It uses this Windows user's real Sprechly install and data, and stops any running Sprechly.
param([string]$Setup = (Get-ChildItem "$PSScriptRoot\..\..\dist\Sprechly-Setup-*.exe" | Sort-Object LastWriteTime | Select-Object -Last 1).FullName)
$ErrorActionPreference = 'Stop'
$app = "$env:LOCALAPPDATA\Programs\Sprechly"
$python = "$app\python\python.exe"
$data = "$env:LOCALAPPDATA\Sprechly"
$shortcut = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Sprechly.lnk"
$uninstallKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{6B0E4C1B-3B0B-4B52-9C0E-5A0D7C0F5E21}_is1'
$failed = 0

function Check($name, $ok) {
    if ($ok) { "PASS $name" } else { "FAIL $name"; $script:failed++ }
}
# Only Sprechly's own launcher, never another program's launch.py.
function Launchers {
    @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object {
        $_.ExecutablePath -eq $python -and $_.CommandLine -like "*`"$app\launch.py`"*" })
}
# Like closing Sprechly's window, which also ends the voice and translation it started.
function Quit {
    $all = @(Get-CimInstance Win32_Process)
    $ids = @(Launchers | ForEach-Object { $_.ProcessId })
    for ($i = 0; $i -lt $ids.Count; $i++) {
        $ids += @($all | Where-Object { $_.ParentProcessId -eq $ids[$i] -and $ids -notcontains $_.ProcessId } | ForEach-Object { $_.ProcessId })
    }
    if ($ids) { Stop-Process -Id $ids -Force -ErrorAction SilentlyContinue; Wait-Process -Id $ids -Timeout 30 -ErrorAction SilentlyContinue }
}
function StillRunning { (@(Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -like "$app\*" }) | ForEach-Object { $_.CommandLine }) -join ' | ' }
# The port the running copy wrote into its lock; reading only the start avoids the locked byte.
function RunningPort {
    try {
        $stream = [IO.File]::Open("$data\running-app.lock", 'Open', 'Read', 'ReadWrite')
        try { $bytes = New-Object byte[] 16; $count = $stream.Read($bytes, 0, 16) } finally { $stream.Close() }
        [int][Text.Encoding]::ASCII.GetString($bytes, 0, $count).Trim([char]0, ' ')
    } catch { 0 }
}
function Request($path, $body) {
    $url = "http://127.0.0.1:$(RunningPort)$path"
    if ($body) {
        Invoke-RestMethod $url -Method Post -ContentType 'application/json' -Headers @{ Origin = "http://127.0.0.1:$(RunningPort)" } `
            -Body ([Text.Encoding]::UTF8.GetBytes(($body | ConvertTo-Json)))
    } else { Invoke-RestMethod $url }
}
# Sprechly answers, and with this user's library rather than another app's or folder's.
function Answers {
    foreach ($i in 1..120) {
        try { if ((Request '/api/status').library_dir -eq "$data\library") { return $true } } catch {}
        Start-Sleep -Milliseconds 500
    }
    $false
}
function RunSetup($arguments) {
    $process = Start-Process $Setup "/VERYSILENT /SUPPRESSMSGBOXES $arguments" -PassThru
    $process.WaitForExit(600000) | Out-Null
    Quit
    $process.ExitCode
}
$sentence = 'Der Prüftext bleibt bei jedem Update erhalten.'
function SampleKept($slug) {
    $item = "$data\library\$slug\item.json"
    (Test-Path $item) -and (Get-Content $item -Raw -Encoding UTF8).Contains($sentence)
}

"Installer: $Setup"
Quit
Check 'install' ((RunSetup '') -eq 0 -and (Test-Path $python))
explorer.exe $shortcut
Check 'first start answers with this library' (Answers)
$slug = (Request '/api/library/speech-text' @{ title = 'Smoke test'; text = $sentence }).slug
Check 'sample text saved' (SampleKept $slug)
$second = Start-Process $python "-I `"$app\launch.py`"" -WorkingDirectory $app -PassThru
$ended = $second.WaitForExit(30000)
$running = @(Launchers).Count
Check "second start only opens the running copy (ended: $ended, copies running: $running)" ($ended -and $running -eq 1)
Quit
Check 'update' ((RunSetup '') -eq 0)
explorer.exe $shortcut
Check 'start after update answers' (Answers)
Check 'sample text kept by the update' ((SampleKept $slug) -and ((Request '/api/library/list').items.slug -contains $slug))
Quit
# A file Setup did not install, as Python can write later.
Set-Content "$app\python\written-later.txt" 'x'
Start-Process (Get-ItemProperty $uninstallKey).UninstallString.Trim('"') '/VERYSILENT /SUPPRESSMSGBOXES' | Out-Null
# The uninstaller hands over to a copy of itself in %TEMP% (which StillRunning does not
# see) and exits at once, and removes the app folder after its entry, so wait for both.
foreach ($i in 1..240) {
    if (-not (Test-Path $uninstallKey) -and -not (Test-Path $app)) { break }
    Start-Sleep -Milliseconds 500
}
Check "uninstall removes the program (still running: $(StillRunning))" (-not (Test-Path $app))
Check 'uninstall keeps the sample text' (SampleKept $slug)
Check 'reinstall' ((RunSetup '') -eq 0 -and (Test-Path $python))
explorer.exe $shortcut
Check 'reinstalled app lists the sample text' ((Answers) -and ((Request '/api/library/list').items.slug -contains $slug))
Request '/api/library/delete' @{ slug = $slug } | Out-Null
Quit
if ($failed) { "$failed check(s) failed."; exit 1 }
'All checks passed.'
