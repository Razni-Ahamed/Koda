# Run every development fixture in one or more arms. Each arm starts and stops its own model server.
# Resumable: a case is skipped when the arm already has a completed run (summary.json) for it.
# Usage from the repository root:  powershell -File pilot/run_suite.ps1 [-Arms A,B,C]
param([string[]]$Arms = @('A', 'B'))
Set-Location (Split-Path $PSScriptRoot -Parent)
$py = 'evaluation-owner/marshmallow-1359/.venv/Scripts/python.exe'
$sysPy = (Get-Command python).Source
$root = '/home/razniahamed/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu'
$koda = '/home/razniahamed/.local/share/koda'
$dataset = 'evaluation-owner/marshmallow-1359/dev.parquet'
$pkgs = @{
    'marshmallow-1359' = 'repo-pytest-v1'; 'pvlib-1606' = 'pvlib-1606-v1'; 'sqlfluff-1517' = 'sqlfluff-1517-v1'
    'pvlib-1072' = 'pvlib-dev-v1'; 'pvlib-1154' = 'pvlib-dev-v1'; 'pvlib-1707' = 'pvlib-dev-v1'; 'pvlib-1854' = 'pvlib-dev-v1'
    'pydicom-1139' = 'pytest7-v1'; 'pydicom-1413' = 'pytest7-v1'; 'pydicom-1256' = 'repo-pytest-v1'; 'pydicom-1694' = 'repo-pytest-v1'
    'astroid-1196' = 'astroid-v1'; 'astroid-1866' = 'astroid-v1'
}
$adapter = 'models/pi-adapter/Qwen3.8-27B-pi-lora-F16.gguf'
$defs = @{
    A = @{ Name = 'A-uncensored-medium'; Model = 'uncensored-q4'; Lora = ''; Thinking = 'medium'
           Prefix = 'medium-max-budget-96k-guard-uncensored-q4-' }
    B = @{ Name = 'B-standard-pi-off'; Model = 'standard-q4'; Lora = $adapter; Thinking = 'off'
           Prefix = 'max-budget-96k-lora-guard-standard-q4-' }
    C = @{ Name = 'C-uncensored-medium-cap8k'; Model = 'uncensored-q4'; Lora = ''; Thinking = 'medium'
           Prefix = 'medium-max-budget-96k-cap8k-guard-uncensored-q4-'; Extra = @('--turn-tokens', '8192') }
}
foreach ($key in $Arms) {
    $arm = $defs[$key]
    $todo = $pkgs.Keys | Sort-Object | Where-Object {
        -not (Get-ChildItem "evaluation-owner/$_/runs/$($arm.Prefix)*/summary.json" -ErrorAction SilentlyContinue) }
    if (-not $todo) { Write-Output "##### arm $($arm.Name): nothing left"; continue }
    $env:KODA_MODEL = $arm.Model; $env:KODA_CTX = '98304'
    $env:KODA_LORA = if ($arm.Lora) { (Resolve-Path $arm.Lora).Path } else { '' }
    $server = Start-Process -FilePath $sysPy -ArgumentList '-u', 'baseline/serve.py' -PassThru -WindowStyle Hidden
    for ($i = 0; $i -lt 300; $i++) {
        try { if ((Invoke-WebRequest http://127.0.0.1:18384/health -UseBasicParsing -TimeoutSec 2).Content -match 'ok') { break } } catch {}
        Start-Sleep 1
    }
    Write-Output "##### arm $($arm.Name) cases=$($todo.Count) adapters=$((Invoke-WebRequest http://127.0.0.1:18384/lora-adapters -UseBasicParsing).Content) $(Get-Date -Format HH:mm:ss)"
    foreach ($case in $todo) {
        Write-Output "===== $($arm.Name) $case $(Get-Date -Format HH:mm:ss)"
        & $py pilot/run_repository.py "evaluation-owner/$case" --case $case --dataset $dataset `
            --python-root $root --packages "$koda/$($pkgs[$case])" `
            --thinking $arm.Thinking --max-budget --loop-guard @($arm.Extra) 2>&1 | Select-String -NotMatch '^Turn \d+:'
        Write-Output "exit=$LASTEXITCODE"
    }
    # Stop only this arm's launcher and the server it started, by process number.
    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$($server.Id) AND Name='llama-server.exe'"
    @($children.ProcessId) + $server.Id | Where-Object { $_ } | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue }
    Start-Sleep 5
}
Write-Output "##### done $(Get-Date -Format HH:mm:ss)"
