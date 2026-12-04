# SnapGlobal 守护脚本：端口没监听就拉起 Web 服务
$ErrorActionPreference = 'SilentlyContinue'
$root = 'D:\跨境电商\daigou'
Set-Location $root

$listening = Get-NetTCPConnection -LocalPort 8004 -State Listen -ErrorAction SilentlyContinue
if ($listening) { exit 0 }

$env:PYTHONIOENCODING = 'utf-8'
$env:PORT = '8004'
$env:SECRET_KEY = 'dsh-local-repro-2026'
Start-Process -FilePath (Join-Path $root 'venv\Scripts\python.exe') `
    -ArgumentList 'src\web_server.py' `
    -WorkingDirectory $root `
    -RedirectStandardOutput (Join-Path $root 'logs\web_stdout.log') `
    -RedirectStandardError (Join-Path $root 'logs\web_stderr.log') `
    -WindowStyle Hidden
