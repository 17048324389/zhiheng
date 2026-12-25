$mobileFile=Join-Path $PSScriptRoot 'build/iphone.pid'
if (Test-Path $mobileFile) {
 $mobileId=[int](Get-Content $mobileFile)
 $mobile=Get-CimInstance Win32_Process -Filter "ProcessId=$mobileId"
 if ($mobile -and $mobile.Name -eq 'python.exe' -and $mobile.CommandLine.Contains((Join-Path $PSScriptRoot 'iphone.py'))) {
    Stop-Process -Id $mobileId
 }
}
$file=Join-Path $PSScriptRoot 'build/server.pid'
if (Test-Path $file) {
 $idNumber=[int](Get-Content $file)
 $proc=Get-CimInstance Win32_Process -Filter "ProcessId=$idNumber"
 if ($proc -and $proc.Name -eq 'python.exe' -and $proc.CommandLine.Contains((Join-Path $PSScriptRoot 'server.py'))) {
    Stop-Process -Id $idNumber
 }
}
