# Builds dist\ClaudeLimits.exe (single file, no console window).
# Requires: python -m pip install pyinstaller
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
Push-Location $here
try {
    python -m PyInstaller --noconfirm --clean --onefile --windowed `
        --name ClaudeLimits --icon assets\robot.ico claude_limits.pyw
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "Built $here\dist\ClaudeLimits.exe"
} finally {
    Pop-Location
}
