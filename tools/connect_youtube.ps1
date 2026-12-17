# Connect the English Teacher YouTube channel on Windows using a Google Desktop OAuth client.
param([string]$ClientJson)
$ErrorActionPreference = 'Stop'
if (-not $ClientJson) {
    Add-Type -AssemblyName System.Windows.Forms
    $picker = New-Object System.Windows.Forms.OpenFileDialog
    $picker.Title = 'English Teacher - Google Desktop OAuth JSON'
    $picker.Filter = 'Google OAuth client (*.json)|*.json'
    if ($picker.ShowDialog() -ne 'OK') { return }
    $ClientJson = $picker.FileName
}
$ClientJson = (Resolve-Path -LiteralPath $ClientJson).Path
$repo = 'englishrobotai-create/EnglishTeacher'
$privateDir = Join-Path $env:LOCALAPPDATA ('EnglishTeacherOAuth-' + [guid]::NewGuid())
$null = New-Item -ItemType Directory -Path $privateDir
$config = Join-Path $privateDir 'youtube-oauth.json'
try {
    $codeDir = Join-Path $privateDir 'project'
    $null = New-Item -ItemType Directory -Path $codeDir
    $pilot = Join-Path $codeDir 'youtube_pilot.py'
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$repo/main/youtube_pilot.py" -OutFile $pilot
    py -3 -m venv (Join-Path $privateDir 'venv')
    if ($LASTEXITCODE) { throw 'Python 3 is required. Install Python 3 and retry.' }
    $pythonExe = Join-Path $privateDir 'venv\Scripts\python.exe'
    $previousPipConfig = $env:PIP_CONFIG_FILE
    try {
        # Windows' null device disables even system and venv pip.ini files.
        $env:PIP_CONFIG_FILE = 'nul'
        Write-Host 'Installing YouTube packages from https://pypi.org ...'
        & $pythonExe -m pip --isolated --disable-pip-version-check install --index-url 'https://pypi.org/simple' 'google-api-python-client>=2,<3' 'google-auth-oauthlib>=1,<2'
        if ($LASTEXITCODE) { throw 'The YouTube packages could not be installed from PyPI.' }
    } finally {
        $env:PIP_CONFIG_FILE = $previousPipConfig
    }
    & $pythonExe $pilot authorize --client-json $ClientJson --output $config
    if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $config)) { throw 'The English Teacher channel was not authorized.' }
    $lessonDir = Join-Path $codeDir 'lessons'
    $null = New-Item -ItemType Directory -Path $lessonDir
    $sample = 'lessons/2026-12-17-19.mp4'
    $revision = '1311f9991e665b40ffbd8c98b108a9c45a7a79f2'
    Invoke-WebRequest -UseBasicParsing "https://raw.githubusercontent.com/$repo/$revision/$sample" -OutFile (Join-Path $codeDir $sample)
    $env:YOUTUBE_PILOT_OAUTH = Get-Content -Raw -LiteralPath $config
    try {
        & $pythonExe $pilot private-test --date 2026-12-17 --hour 19
        if ($LASTEXITCODE) { throw 'Private YouTube upload not verified. Inspect Studio before retrying.' }
    } finally {
        Remove-Item Env:YOUTUBE_PILOT_OAUTH -ErrorAction SilentlyContinue
    }
    $stored = $false
    if (Get-Command gh -ErrorAction SilentlyContinue) {
        Get-Content -Raw -LiteralPath $config | gh secret set YOUTUBE_PILOT_OAUTH --repo $repo
        $stored = $LASTEXITCODE -eq 0
    }
    if (-not $stored) {
        Start-Process "https://github.com/$repo/settings/secrets/actions/new"
        Write-Host "Secret name: YOUTUBE_PILOT_OAUTH"
        Write-Host "Copy the JSON from this local file into the GitHub secret field: $config"
        Read-Host 'Press Enter after saving the secret on GitHub' | Out-Null
    }
} finally {
    if (Test-Path -LiteralPath $privateDir) { Remove-Item -LiteralPath $privateDir -Recurse -Force }
}
