# Builds dist\DocumentSorter (portable folder) and, if Inno Setup is installed, DocumentSorterSetup.exe.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
uv run pyinstaller packaging\docsorter.spec --noconfirm --distpath dist --workpath build
$size = [math]::Round((Get-ChildItem dist\DocumentSorter -Recurse | Measure-Object Length -Sum).Sum / 1MB)
Write-Host "Portable folder: dist\DocumentSorter ($size MB)"
$iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $iscc) { $iscc = Get-Item "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" -ErrorAction SilentlyContinue | Select-Object -First 1 }
if ($iscc) {
    & $iscc.FullName packaging\installer.iss
    Write-Host "Installer: dist\DocumentSorterSetup.exe"
} else {
    Compress-Archive -Path dist\DocumentSorter -DestinationPath dist\DocumentSorter-portable.zip -Force
    Write-Host "Inno Setup not found: made dist\DocumentSorter-portable.zip instead (unzip and run DocumentSorter.exe)."
}
