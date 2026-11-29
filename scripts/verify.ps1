# 一键验证（Windows）：装依赖 → 跑全量用例 → 打印退出码。
# 用法：pwsh scripts/verify.ps1
$ErrorActionPreference = "Continue"
$py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
Write-Output "== python =="
& $py -V
Write-Output "== install =="
& $py -m pip install --quiet --disable-pip-version-check -r requirements.txt
Write-Output "== pytest =="
& $py -m pytest -q
$code = $LASTEXITCODE
Write-Output "== exit code: $code =="
exit $code
