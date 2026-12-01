# Wipes the local demo database (sample leads only) and imports both workflows.
# Run only while n8n is stopped.
Set-Location $PSScriptRoot
$data = Join-Path $PSScriptRoot 'data'
if (Test-Path $data) { Remove-Item -Recurse -Force $data }
$env:N8N_USER_FOLDER = $data
$env:N8N_DIAGNOSTICS_ENABLED = 'false'
npx n8n import:workflow --input=alert-sink.json
npx n8n import:workflow --input=lead-intake.json
npx n8n publish:workflow --id=AlertSink00000001
npx n8n publish:workflow --id=LeadIntake0000001
