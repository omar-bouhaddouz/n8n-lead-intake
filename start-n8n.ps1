# Starts n8n locally (only reachable from this PC). Data is kept in .\data
Set-Location $PSScriptRoot
$env:N8N_USER_FOLDER = Join-Path $PSScriptRoot 'data'
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
$env:N8N_HOST = 'localhost'
$env:N8N_LISTEN_ADDRESS = '127.0.0.1'
npx n8n start
