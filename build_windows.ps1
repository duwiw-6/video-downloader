$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    python -m PyInstaller --noconfirm --clean --name VideoDownloader --add-data 'static;static' --collect-all yt_dlp run.py
    if ($LASTEXITCODE -ne 0) { throw 'PyInstaller build failed' }
    python scripts/smoke_test.py dist/VideoDownloader/VideoDownloader.exe
    if ($LASTEXITCODE -ne 0) { throw 'Packaged application smoke test failed' }
} finally {
    Pop-Location
}
