# 文件管家 · 安装程序（onedir 版）
# 双击「安装.bat」调用；无需管理员权限，安装到当前用户目录。

$ErrorActionPreference = 'Stop'
$AppName    = '文件管家'
$ExeName    = 'FileButler.exe'
$SourceDir  = Join-Path $PSScriptRoot 'FileButler'   # onedir 产物目录
$InstallDir = Join-Path $env:LOCALAPPDATA 'FileButler'

function Write-Step($msg) { Write-Host "  $msg" -ForegroundColor Cyan }
function Write-Ok($msg)   { Write-Host "  $msg" -ForegroundColor Green }

Clear-Host
Write-Host "==========================================" -ForegroundColor White
Write-Host "   文件管家 · 安装向导" -ForegroundColor White
Write-Host "==========================================" -ForegroundColor White
Write-Host ""

if (-not (Test-Path (Join-Path $SourceDir $ExeName))) {
    Write-Host "找不到程序目录 FileButler\，请确认它和本安装脚本在同一目录。" -ForegroundColor Red
    Read-Host "按回车退出"; exit 1
}

Write-Step "安装位置：$InstallDir"
Write-Step "正在复制程序文件（保留已有设置与示例数据）…"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
# 覆盖程序文件，但绝不删除整个安装目录：
# 其中还可能保存 filebutler.db、回收站和用户自行创建的示例文件。
Copy-Item (Join-Path $SourceDir '*') $InstallDir -Recurse -Force
Write-Ok "程序已复制，已有数据已保留"

Write-Step "正在创建桌面快捷方式…"
$desktop = [Environment]::GetFolderPath('Desktop')
$lnkPath = Join-Path $desktop "$AppName.lnk"
$shell = New-Object -ComObject WScript.Shell
$lnk = $shell.CreateShortcut($lnkPath)
$lnk.TargetPath = Join-Path $InstallDir $ExeName
$lnk.WorkingDirectory = $InstallDir
$lnk.Description = '文件管家 · 桌面文件整理助手'
$lnk.Save()
Write-Ok "桌面快捷方式已创建"

Write-Step "正在创建开始菜单项…"
$startMenu = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\FileButler'
New-Item -ItemType Directory -Force -Path $startMenu | Out-Null
$lnk2 = $shell.CreateShortcut((Join-Path $startMenu "$AppName.lnk"))
$lnk2.TargetPath = Join-Path $InstallDir $ExeName
$lnk2.WorkingDirectory = $InstallDir
$lnk2.Save()
Write-Ok "开始菜单项已创建"

$uninstall = @"
`$ErrorActionPreference='SilentlyContinue'
Remove-Item '$InstallDir' -Recurse -Force
Remove-Item '$lnkPath' -Force
Remove-Item '$startMenu' -Recurse -Force
Write-Host '文件管家已卸载。' -ForegroundColor Green
Start-Sleep -Seconds 2
"@
Set-Content -Path (Join-Path $InstallDir '卸载.ps1') -Value $uninstall -Encoding UTF8

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "   安装完成！" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "双击桌面「文件管家」图标即可使用。" -ForegroundColor White
Write-Host "首次使用：设置 → 填 DeepSeek API Key → 载入示例文件夹 → 概览 → 重新扫描。" -ForegroundColor Gray
Write-Host ""
$run = Read-Host "现在启动文件管家？(Y/n)"
if ($run -ne 'n' -and $run -ne 'N') {
    Start-Process (Join-Path $InstallDir $ExeName)
}
