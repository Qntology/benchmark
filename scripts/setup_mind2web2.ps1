# Windows PowerShell: Mind2Web 2 dev 환경 셋업
$ErrorActionPreference = 'Stop'

$bench = Join-Path $env:USERPROFILE 'bench'
New-Item -ItemType Directory -Force -Path $bench | Out-Null
$repo = Join-Path $bench 'Mind2Web-2'

if (-not (Test-Path (Join-Path $repo '.git'))) {
    git clone https://github.com/OSU-NLP-Group/Mind2Web-2.git $repo
}

Set-Location $repo
git rev-parse HEAD
uv sync
uv run patchright install chromium
