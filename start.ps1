# 使用当前项目目录下的可移植运行时，不更改系统 PATH。
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
$runtime=Join-Path $PSScriptRoot '.runtime\python312'
$portable=Join-Path $runtime 'python.exe'
$bundle=Join-Path $PSScriptRoot 'offline\python-3.12.10-embed-amd64.zip'
$python=$null
function Test-ZhihengPython([string]$exe){
    if (!(Test-Path -LiteralPath $exe -PathType Leaf)) {return $false}
    try{
        & $exe -I -c "import sys,sqlite3,ssl,webbrowser;sys.exit(0 if sys.version_info >= (3,10) else 1)" 2>$null
        return $LASTEXITCODE -eq 0
    }catch{return $false}
}
if(Test-ZhihengPython $portable){$python=$portable}
if(!$python -and !(Test-Path -LiteralPath $bundle)){
    foreach($name in 'python.exe','python3.exe','py.exe'){
        $found=Get-Command $name -CommandType Application -ErrorAction SilentlyContinue
        if($found -and $found.Source -notlike '*\WindowsApps\*' -and (Test-ZhihengPython $found.Source)){
            $python=$found.Source
            break
        }
    }
}
if(!$python){
    if(![Environment]::Is64BitOperatingSystem){throw '请安装 Python 3.10 或更新版再试。'}
    $null=New-Item -ItemType Directory -Force -Path $runtime
    if(!(Test-Path -LiteralPath $bundle)){
        Write-Host '正在从 python.org 下载便携 Python，只需首次下载。也可使用 Releases 中的 Windows 离线包。'
        $bundle=Join-Path $PSScriptRoot '.runtime\python.zip'
        $ProgressPreference='SilentlyContinue'
        [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip' -OutFile $bundle -TimeoutSec 100
    }
    if((Get-FileHash -LiteralPath $bundle -Algorithm SHA256).Hash -ne '4ACBED6DD1C744B0376E3B1CF57CE906F9DC9E95E68824584C8099A63025A3C3'){
        throw '运行环境压缩包校验失败，请重新下载项目。'
    }
    Expand-Archive -LiteralPath $bundle -DestinationPath $runtime -Force
    Set-Content -LiteralPath (Join-Path $runtime 'python312._pth') -Encoding Ascii -Value @('python312.zip','.','..\..')
    if(!(Test-ZhihengPython $portable)){throw '便携 Python 无法启动，请安装 Windows x64 版 Python 3.12。'}
    $python=$portable
}
Write-Host '知衡演示版  |  保持此窗口运行，按 Ctrl+C 结束。'
Write-Host '如果浏览器没有自动打开，请访问 http://127.0.0.1:8765/'
& $python (Join-Path $PSScriptRoot 'server.py') --demo --open
exit $LASTEXITCODE
