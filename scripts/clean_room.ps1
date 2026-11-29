# 干净环境复跑：导出受版本管理的文件 -> 新建 venv -> 装依赖 -> 跑全量用例与单文件离线版。
# 用法（仓库根目录）：powershell -NoProfile -ExecutionPolicy Bypass -File scripts/clean_room.ps1
$ErrorActionPreference = 'Stop'
$R = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$clean = Join-Path ([System.IO.Path]::GetTempPath()) ('cleanroom-' + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $clean -Force | Out-Null
git -C $R archive --format=zip -o (Join-Path $clean 'src.zip') HEAD
Expand-Archive -Path (Join-Path $clean 'src.zip') -DestinationPath (Join-Path $clean 'src')
Remove-Item (Join-Path $clean 'src.zip')
Set-Location (Join-Path $clean 'src')
$sha = (git -C $R rev-parse --short HEAD)
$files = (Get-ChildItem -Recurse -File | Measure-Object).Count
python -m venv .venv
$pip = (& .\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -r requirements.txt 2>&1 | Out-String).Trim()
$pyv = (& .\.venv\Scripts\python.exe -c 'import sys;print(sys.version.split()[0])')
$ptv = ((& .\.venv\Scripts\python.exe -m pip show pytest | Select-String '^Version:').ToString() -replace 'Version:\s*','').Trim()
$fv = ((& .\.venv\Scripts\python.exe -m pip show fastapi | Select-String '^Version:').ToString() -replace 'Version:\s*','').Trim()
$out = (& .\.venv\Scripts\python.exe -m pytest -q 2>&1 | Out-String).Trim()
$code = $LASTEXITCODE
$sa = (& .\.venv\Scripts\python.exe standalone/rule_extract_standalone.py 2>&1 | Out-String).Trim()
$saj = (& .\.venv\Scripts\python.exe -c "import json,pathlib;d=json.loads(pathlib.Path('fixtures/cases.json').read_text(encoding='utf-8'));print('cases='+str(len(d['cases'])))" 2>&1 | Out-String).Trim()
$L = @()
$L += 'clean-room rerun (no local leftovers)'
$L += '--------'
$L += 'commit: ' + $sha
$L += 'files_extracted: ' + $files
$L += 'python: ' + $pyv
$L += 'pytest: ' + $ptv
$L += 'fastapi: ' + $fv
$L += 'venv: fresh python -m venv .venv inside the extracted tree (temp dir, not the working copy)'
$L += 'install: pip install -r requirements.txt'
$L += ($pip -split "`n" | Where-Object { $_ -match 'Successfully installed' } | ForEach-Object { '  ' + $_.Trim() })
$L += 'standalone: ' + $sa
$L += 'fixtures: ' + $saj
$L += ''
$L += 'pytest output:'
$L += ($out -split "`n" | ForEach-Object { '  ' + $_.TrimEnd() })
$L += ''
$L += 'exit_code: ' + $code
$L += 'verdict: ' + $(if ($code -eq 0 -and $sa -like 'PASS*') {'PASS'} else {'FAIL'})
$target = Join-Path $R 'docs\checks\clean-run.log'
[System.IO.File]::WriteAllText($target, ($L -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
Get-Content $target -Encoding UTF8 | Out-String
