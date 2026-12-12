$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { throw 'Run setup.cmd first.' }
dotnet build dock -c Release
if ($LASTEXITCODE) { throw 'Dock build failed.' }
$exe = (Resolve-Path 'dock\bin\Release\net8.0-windows\Nadhra.Dock.exe').Path
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $PSScriptRoot 'Nadhra.lnk'))
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.Description = 'Nadhra hands-free desktop control'
$shortcut.IconLocation = (Join-Path $PSScriptRoot 'dock\Iris.ico') + ',0'
$shortcut.Save()
Write-Output 'Double-click Nadhra in the project folder.'
