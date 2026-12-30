# One-click offline demos (no API keys, no model, no network).
# Usage (from the repository root):
#   powershell -ExecutionPolicy Bypass -File examples\run-offline-demos.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
if (Test-Path -LiteralPath $venvPython) {
  $python = $venvPython
} else {
  $python = 'python'
}
Push-Location -LiteralPath $root
try {
  Write-Host '[1/2] my-paper-search offline demo (synthetic records)'
  & $python -X utf8 -B '.opencode\skills\my-paper-search\scripts\offline_demo.py'
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

  Write-Host '[2/2] ResearchRabbit plugin offline demo (demo metadata)'
  & node 'plugins\dsh-researchrabbit-assistant\demo\run.mjs'
  if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
  Pop-Location
}
