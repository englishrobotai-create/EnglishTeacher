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
    $pilot = Join-Path $PSScriptRoot '..\youtube_pilot.py'
    if (-not (Test-Path -LiteralPath $pilot)) {
        $pilot = Join-Path $privateDir 'youtube_pilot.py'
        Invoke-WebRequest "https://raw.githubusercontent.com/$repo/main/youtube_pilot.py" -OutFile $pilot
    }
    py -3 -m venv (Join-Path $privateDir 'venv')
    if ($LASTEXITCODE) { throw 'Python 3 is required. Install Python 3 and retry.' }
    $pythonExe = Join-Path $privateDir 'venv\Scripts\python.exe'
    & $pythonExe -m pip install --quiet 'google-api-python-client>=2,<3' 'google-auth-oauthlib>=1,<2'
    if ($LASTEXITCODE) { throw 'Python dependencies could not be installed.' }
    & $pythonExe $pilot authorize --client-json $ClientJson --output $config
    if ($LASTEXITCODE -or -not (Test-Path -LiteralPath $config)) { throw 'The English Teacher channel was not authorized.' }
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
