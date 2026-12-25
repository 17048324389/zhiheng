# Portable Android command-line SDK for Windows x64. No system PATH changes.
$ErrorActionPreference='Stop'
$sdk="$env:LOCALAPPDATA\ExamLab"
New-Item -ItemType Directory -Force $sdk | Out-Null
function Install-ExamTool($url,$entry,$dest) {
    if(Test-Path "$sdk\$dest"){return}
    $temp=New-Item -ItemType Directory -Path (Join-Path $sdk ([Guid]::NewGuid().ToString()))
    curl.exe --fail --location --retry 2 $url -o "$temp\tool.zip"
    if($LASTEXITCODE){throw "Download failed: $url"}
    tar.exe -xf "$temp\tool.zip" -C $temp
    if($LASTEXITCODE){throw "Extraction failed: $entry"}
    $path=(Get-ChildItem $temp -Directory -Filter $entry | Select-Object -First 1).FullName
    if(!$path){throw "Missing $entry"}
    New-Item -ItemType Directory -Force (Split-Path "$sdk\$dest") | Out-Null
    Move-Item -LiteralPath $path -Destination "$sdk\$dest"
    Remove-Item -LiteralPath "$temp\tool.zip"
}
if(!(Get-ChildItem "$sdk\jdk-17*" -Directory)){
    Install-ExamTool 'https://aka.ms/download-jdk/microsoft-jdk-17-windows-x64.zip' 'jdk-17*' 'jdk-17'
}
$base='https://dl.google.com/android/repository/'
Install-ExamTool ($base+'platform-35_r02.zip') 'android-35' 'platforms\android-35'
Install-ExamTool ($base+'build-tools_r35_windows.zip') 'android-15' 'build-tools\35.0.0'
Install-ExamTool ($base+'platform-tools-latest-windows.zip') 'platform-tools' 'platform-tools'
"sdk.dir="+$sdk.Replace('\','/') | Set-Content "$PSScriptRoot\android\local.properties" -Encoding ascii
& "$PSScriptRoot\build.ps1"
