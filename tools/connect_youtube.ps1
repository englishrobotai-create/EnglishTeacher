# English Teacher channel setup for Windows PowerShell 5.1 and newer.
param([string]$ClientJson)
$ErrorActionPreference = 'Stop'
$repo = 'englishrobotai-create/EnglishTeacher'
$channel = 'UCn59OQGyIixTod-kPc1OEkA'

function Read-EnglishClient([string]$path) {
    $obj = Get-Content -Raw -LiteralPath $path | ConvertFrom-Json
    $app = $obj.installed
    if ($app.project_id -ceq 'englishrobotai-shorts' -and $app.client_id -like '*.apps.googleusercontent.com' -and
        $app.client_secret -and $app.token_uri -ceq 'https://oauth2.googleapis.com/token' -and
        $app.auth_uri -cin @('https://accounts.google.com/o/oauth2/auth', 'https://accounts.google.com/o/oauth2/v2/auth')) {
        return $app
    }
}

function Find-EnglishClient {
    $locations = @($PSScriptRoot, [Environment]::GetFolderPath('DesktopDirectory'), (Join-Path $env:USERPROFILE 'Downloads'))
    $folderKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders'
    $known = (Get-ItemProperty -LiteralPath $folderKey -ErrorAction SilentlyContinue).'{374DE290-123F-4565-9164-39C4925E467B}'
    if ($known) { $locations += [Environment]::ExpandEnvironmentVariables($known) }
    $files = foreach ($dir in ($locations | Where-Object { $_ } | Select-Object -Unique)) {
        if (Test-Path -LiteralPath $dir -PathType Container) {
            Get-ChildItem -LiteralPath $dir -Filter 'client_secret_*.json' -File -ErrorAction SilentlyContinue
        }
    }
    foreach ($file in ($files | Sort-Object LastWriteTimeUtc -Descending)) {
        try { if (Read-EnglishClient $file.FullName) { return $file.FullName } } catch { continue }
    }
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    try {
        $picker.Title = 'Google Cloud dosyanizi secin (client_secret_...)'
        $picker.Filter = 'Google OAuth JSON (*.json)|*.json'
        if ($picker.ShowDialog() -eq 'OK') { return $picker.FileName }
    } finally { $picker.Dispose() }
}

function Get-SetupGh([string]$work) {
    $installed = Get-Command gh.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($installed) { return $installed.Source }
    $version = '2.108.0'
    if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64' -or $env:PROCESSOR_ARCHITEW6432 -eq 'ARM64') {
        $arch = 'arm64'
        $hash = 'b5c83ab9c836e89ebbe779902495565903b9eddf98688c7bf4af8898693c087e'
    } else {
        $arch = 'amd64'
        $hash = 'fbf16c540c4c167fd0b55da15e52cd62ee47a36bdb54e3092583699eff301ef7'
    }
    Write-Host 'Resmi GitHub baglanti araci hazirlaniyor...'
    $zip = Join-Path $work 'gh.zip'
    Invoke-WebRequest -UseBasicParsing "https://github.com/cli/cli/releases/download/v$version/gh_${version}_windows_$arch.zip" -OutFile $zip
    if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ine $hash) { throw 'GitHub indirmesi dogrulanamadi.' }
    $bin = Join-Path $work 'gh'
    Expand-Archive -LiteralPath $zip -DestinationPath $bin
    $exe = @(Get-ChildItem -LiteralPath $bin -Filter gh.exe -File -Recurse)
    if ($exe.Count -ne 1) { throw 'GitHub araci bulunamadi.' }
    return $exe[0].FullName
}

if (-not $ClientJson) { $ClientJson = Find-EnglishClient }
if (-not $ClientJson) { return }
$ClientJson = (Resolve-Path -LiteralPath $ClientJson).Path
$app = Read-EnglishClient $ClientJson
if (-not $app) { throw 'Bu JSON EnglishRobotAI Shorts projesine ait masaustu istemcisi degil.' }
Write-Host 'EnglishRobotAI Shorts dosyasi bulundu.'
$work = Join-Path $env:LOCALAPPDATA ('EnglishTeacherOAuth-' + [guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $work
$config = Join-Path $work 'youtube-oauth.json'
try {
    $code = Join-Path $work 'project'
    $null = New-Item -ItemType Directory -Path $code
    $pilot = Join-Path $code 'youtube_pilot.py'
    # This reviewed revision checks the channel ID and reuses a verified private pilot.
    $pilotRev = 'ec50933905ea18c44d9b388ab41ac910ae4b5001'
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$repo/$pilotRev/youtube_pilot.py" -OutFile $pilot
    py -3 -m venv (Join-Path $work 'venv')
    if ($LASTEXITCODE) { throw 'Python 3 baslatilamadi.' }
    $pythonExe = Join-Path $work 'venv\Scripts\python.exe'
    $previousPipConfig = $env:PIP_CONFIG_FILE
    try {
        $env:PIP_CONFIG_FILE = 'nul'
        Write-Host 'Installing YouTube packages from https://pypi.org ...'
        & $pythonExe -m pip --isolated --disable-pip-version-check install --index-url 'https://pypi.org/simple' 'google-api-python-client>=2,<3' 'google-auth-oauthlib>=1,<2'
        if ($LASTEXITCODE) { throw 'Python paketleri PyPI adresinden indirilemedi.' }
    } finally { $env:PIP_CONFIG_FILE = $previousPipConfig }

    $gh = Get-SetupGh $work
    & $gh auth status --hostname github.com --active | Out-Null
    if ($LASTEXITCODE) {
        Write-Host 'GitHub tarayicida izin isterse englishrobotai-create hesabini secin.'
        & $gh auth login --hostname github.com --git-protocol https --web
        if ($LASTEXITCODE) { throw 'GitHub oturumu onaylanmadi.' }
    }
    & $gh api "repos/$repo/actions/secrets?per_page=1" --silent
    if ($LASTEXITCODE) { throw 'GitHub hesabi EnglishTeacher deposunun yetki ayarlarina erisemedi.' }

    # Resume only this setup's recent, matching authorization when an earlier window is still open.
    $others = Get-ChildItem -LiteralPath $env:LOCALAPPDATA -Directory -Filter 'EnglishTeacherOAuth-*' |
        Where-Object { $_.FullName -ne $work -and $_.Name -match '^EnglishTeacherOAuth-[0-9a-f-]{36}$' -and $_.LastWriteTimeUtc -gt [DateTime]::UtcNow.AddDays(-1) } |
        Sort-Object LastWriteTimeUtc -Descending
    foreach ($dir in $others) {
        $previous = Join-Path $dir.FullName 'youtube-oauth.json'
        if (-not (Test-Path -LiteralPath $previous -PathType Leaf)) { continue }
        try {
            $prior = Get-Content -Raw -LiteralPath $previous | ConvertFrom-Json
            if ($prior.channel_id -ceq $channel -and $prior.client_id -ceq $app.client_id -and
                $prior.client_secret -ceq $app.client_secret -and $prior.refresh_token -and $prior.token_uri -ceq $app.token_uri) {
                Copy-Item -LiteralPath $previous -Destination $config -ErrorAction Stop
                Write-Host 'Onceki Google izni bulundu; kanal dogrulanacak.'
                break
            }
        } catch { continue }
    }
    if (-not (Test-Path -LiteralPath $config)) {
        Write-Host 'Google penceresinde English Teacher kanalini secip yukleme iznini onaylayin.'
        & $pythonExe $pilot authorize --client-json $ClientJson --output $config |
            Where-Object { $_ -notlike 'Channel verified. Copy the local JSON*' } | Out-Host
        if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $config)) { throw 'Google kanal izni tamamlanamadi.' }
    }
    $sample = 'lessons/2026-12-17-19.mp4'
    $revision = '1311f9991e665b40ffbd8c98b108a9c45a7a79f2'
    $null = New-Item -ItemType Directory -Path (Join-Path $code 'lessons')
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$repo/$revision/$sample" -OutFile (Join-Path $code $sample)
    $previousOAuth = $env:YOUTUBE_PILOT_OAUTH
    try {
        $env:YOUTUBE_PILOT_OAUTH = Get-Content -Raw -LiteralPath $config
        & $pythonExe $pilot private-test --date 2026-12-17 --hour 19
        if ($LASTEXITCODE) { throw 'Gizli YouTube test videosu dogrulanamadi. Tekrar denemeden once Studio kontrol edilmeli.' }
    } finally { $env:YOUTUBE_PILOT_OAUTH = $previousOAuth }
    Get-Content -Raw -LiteralPath $config | & $gh secret set YOUTUBE_PILOT_OAUTH --repo $repo
    if ($LASTEXITCODE) { throw 'YouTube izni GitHub deposuna kaydedilemedi.' }
    Write-Host 'YouTube izni GitHub deposuna kaydedildi. Gizli video dogrulandi.'
    & $gh workflow run youtube-lessons.yml --repo $repo --ref main -f mode=check -f hour=16
    if ($LASTEXITCODE) { Write-Warning 'Yetki kaydedildi. GitHub baglanti kontrolu ayrica calistirilmali.' }
} finally {
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
