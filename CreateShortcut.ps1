param([switch]$Desktop)

# Build a local shortcut with a checkout-specific target and icon path.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$destination = if ($Desktop) {
    [Environment]::GetFolderPath('DesktopDirectory')
} else {
    $root
}
$launcher = Join-Path $root 'FieldGuide.cmd'
$icon = Join-Path $root 'btd6tools\ui\fieldguide.ico'
if (!(Test-Path -LiteralPath $launcher) -or !(Test-Path -LiteralPath $icon)) {
    throw 'Field Guide launcher or icon is missing.'
}
$path = Join-Path $destination 'BTD6 Field Guide.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($path)
$shortcut.TargetPath = $launcher
$shortcut.WorkingDirectory = $root
$shortcut.Description = 'BTD6 Field Guide - tower reference and purchase planner'
$shortcut.IconLocation = "$icon,0"
$shortcut.WindowStyle = 7
$shortcut.Save()
Write-Host "Created $path"
