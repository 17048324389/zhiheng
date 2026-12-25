$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$sdk="$env:LOCALAPPDATA\ExamLab"
$env:JAVA_HOME=(Get-ChildItem "$sdk\jdk-17*" -Directory | Select-Object -First 1).FullName
$env:Path="$env:JAVA_HOME\bin;$env:Path"
$bt="$sdk\build-tools\35.0.0"
$jar="$sdk\platforms\android-35\android.jar"
function Confirm-BuildStep { if ($LASTEXITCODE -ne 0) { throw "Build failure: $LASTEXITCODE" } }
New-Item -ItemType Directory -Force build,build/classes | Out-Null
$src='android/app/src/main'
$manifest=(Get-Content -Raw -Encoding UTF8 "$src/AndroidManifest.xml").Replace('<manifest ','<manifest package="cn.examlab.app" ')
[IO.File]::WriteAllText("$PSScriptRoot\build\AndroidManifest.xml",$manifest)
& "$bt\aapt2.exe" compile --dir "$src/res" -o build/res.zip
Confirm-BuildStep
& "$bt\aapt2.exe" link -I $jar --manifest build/AndroidManifest.xml --min-sdk-version 26 --target-sdk-version 35 --version-code 2 --version-name 0.2 -o build/base.apk build/res.zip
Confirm-BuildStep
$files=(Get-ChildItem "$src/java" -Recurse -Filter *.java).FullName
javac.exe -encoding UTF-8 -source 8 -target 8 -bootclasspath "$bt\core-lambda-stubs.jar;$jar" -d build/classes $files
Confirm-BuildStep
jar.exe cf build/app.jar -C build/classes .
Confirm-BuildStep
java.exe -cp "$bt/lib/d8.jar" com.android.tools.r8.D8 --lib $jar --min-api 26 --output build build/app.jar
Confirm-BuildStep
jar.exe uf build/base.apk -C build classes.dex
Confirm-BuildStep
& "$bt/zipalign.exe" -f 4 build/base.apk build/aligned.apk
Confirm-BuildStep
$key="$sdk/debug.jks"
if (!(Test-Path $key)) {
 keytool.exe -genkeypair -alias androiddebugkey -keyalg RSA -keystore $key -storepass android -keypass android -dname "CN=ExamLab Debug" -validity 10000
 Confirm-BuildStep
}
java.exe -jar "$bt/lib/apksigner.jar" sign --ks $key --ks-pass pass:android --out Zhiheng-debug.apk build/aligned.apk
Confirm-BuildStep
java.exe -jar "$bt/lib/apksigner.jar" verify --verbose Zhiheng-debug.apk
Confirm-BuildStep
