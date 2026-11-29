# Creates a "Claude Limits" shortcut on your desktop (and optionally in Startup).
# Usage:  powershell -ExecutionPolicy Bypass -File .\install.ps1 [-Startup]
param([switch]$Startup)

$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$script = Join-Path $here 'claude_limits.pyw'
$icon = Join-Path $here 'assets\robot.ico'

$pythonw = Get-Command pythonw -ErrorAction SilentlyContinue
if (-not $pythonw) {
    Write-Error 'pythonw was not found. Install Python 3.9+ from python.org or the Microsoft Store.'
    exit 1
}
if ($here -like "$env:APPDATA*" -or $here -like "$env:LOCALAPPDATA*") {
    Write-Warning 'This folder is inside AppData. Microsoft Store Python cannot see AppData folders, so the widget may not start. Move it somewhere else (e.g. your user folder) and run this again.'
}

$shell = New-Object -ComObject WScript.Shell
$targets = @([Environment]::GetFolderPath('Desktop'))
if ($Startup) { $targets += [Environment]::GetFolderPath('Startup') }

foreach ($dir in $targets) {
    $lnk = $shell.CreateShortcut((Join-Path $dir 'Claude Limits.lnk'))
    $lnk.TargetPath = $pythonw.Source
    $lnk.Arguments = '"' + $script + '"'
    $lnk.WorkingDirectory = $here
    $lnk.IconLocation = "$icon,0"
    $lnk.Description = 'Your Claude usage limits'
    $lnk.Save()
    Write-Host "Shortcut created in $dir"
}
