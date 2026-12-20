# Build dist\Sprechly-Setup-<version>.exe on Windows. Needs uv and Inno Setup 6 or later:
#   winget install astral-sh.uv JRSoftware.InnoSetup
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path "$PSScriptRoot\..\..").Path
$build = "$root\build\windows"
$stage = "$build\stage"
$python = "$stage\python\python.exe"

function Run($command) {
    & $command @args
    if ($LASTEXITCODE) { throw "$command $args failed with exit code $LASTEXITCODE" }
}

$iscc = Get-ChildItem "$env:LOCALAPPDATA\Programs\Inno Setup*\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup*\ISCC.exe", "$env:ProgramFiles\Inno Setup*\ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $iscc) { throw 'Inno Setup was not found.' }

Set-Location $root
if (Test-Path $build) { Remove-Item $build -Recurse -Force }
New-Item $stage -ItemType Directory | Out-Null

# A standalone Python that works from any folder, with the versions from uv.lock. The local
# voice and translation run on it too, so keep it at TOOL_PYTHON in sprechly/local_downloads.py.
Run uv python install 3.12 --install-dir "$build\python" --no-bin --no-registry
Move-Item (Get-ChildItem "$build\python\cpython-3.12.*" -Directory | Where-Object { -not $_.LinkType } | Select-Object -First 1).FullName "$stage\python"
Run uv export --frozen --no-dev --no-emit-project --quiet -o "$build\requirements.txt"
# From a fresh source package: a plain wheel build reuses build\lib, where removed modules stay.
Run uv build --out-dir "$build\wheel"
$wheel = (Get-ChildItem "$build\wheel\*.whl").FullName
Run uv pip install --python $python --break-system-packages --link-mode copy -r "$build\requirements.txt"
Run uv pip install --python $python --break-system-packages --link-mode copy --no-deps $wheel 'uv==0.11.7' 'msvc-runtime==14.51.36231'
# The voice and translation need the Visual C++ runtime, which a fresh Windows lacks.
foreach ($dll in Get-ChildItem "$stage\python\*140*.dll", "$stage\python\Scripts\*140*.dll") {
    $signature = Get-AuthenticodeSignature $dll.FullName
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') {
        throw "$($dll.Name) is not signed by Microsoft."
    }
}

# Compiled here because the first start would otherwise compile everything. Setup rounds
# file times, so Python must not compare them.
Run $python -m compileall -q --invalidation-mode unchecked-hash "$stage\python\Lib"

Set-Content "$stage\python\sprechly-runtime.txt" "This Python belongs to Sprechly. Setup replaces this folder on updates."
Copy-Item "$PSScriptRoot\launch.py", "$PSScriptRoot\sprechly.ico", "$root\LICENSE" $stage
$version = & $python -c "from importlib.metadata import version; print(version('sprechly'))"
Run $iscc.FullName /Qp "/DAppVersion=$version" "/DStageDir=$stage" "$PSScriptRoot\sprechly.iss"
$installer = "$root\dist\Sprechly-Setup-$version.exe"
# Published with the installer, so people can check their download is this file.
"$((Get-FileHash $installer -Algorithm SHA256).Hash.ToLower())  Sprechly-Setup-$version.exe" | Set-Content -Encoding ascii "$installer.sha256"
Get-Item $installer, "$installer.sha256"
