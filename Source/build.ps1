$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.build/Scripts/python.exe'
    if (-not (Test-Path $python)) {
        py -3.13 -m venv .build
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE) {throw 'Installation failed'}
    }
    & $python make_icon.py
    if ($LASTEXITCODE) {throw 'Icon generation failed'}
    & $python checks.py
    if ($LASTEXITCODE) {throw 'Test failed'}
    & $python -m PyInstaller --noconfirm --onefile --windowed --noupx --icon door.ico --name Кавалок --distpath .. --workpath .pack --exclude-module numpy --add-data "art;art" --add-data "sound;sound" game.py
    if ($LASTEXITCODE) {throw 'Packaging failed'}
    $file = (Resolve-Path '..\Кавалок.exe').Path
    $result = Start-Process -FilePath $file -ArgumentList '--check' -WindowStyle Hidden -Wait -PassThru
    if ($result.ExitCode -ne 0) {throw "Executable test failed $($result.ExitCode)"}
    Write-Output "EXE passed all checks - $file"
} finally {Pop-Location}
