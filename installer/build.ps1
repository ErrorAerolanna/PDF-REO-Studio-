param([switch]$CoreOnly)
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
function Run($exe, [string[]]$arguments) { & $exe @arguments; if ($LASTEXITCODE -ne 0) { throw "$exe failed: $LASTEXITCODE" } }
if (!(Test-Path '.venv\Scripts\python.exe')) {
  if (Get-Command py -ErrorAction SilentlyContinue) { Run 'py' @('-3.12','-m','venv','.venv') }
  else { Run 'python' @('-m','venv','.venv') }
}
$python=(Resolve-Path '.venv\Scripts\python.exe').Path
Run $python @('-m','pip','install','--upgrade','pip')
$req=if($CoreOnly){'requirements.txt'}else{'requirements-full.txt'}
Run $python @('-m','pip','install','-r',$req,'pyinstaller>=6.11,<7','pytest','pip-licenses')
Run $python @('-m','pytest','-q','tests')
foreach($helper in @('assets/windows_print.ps1','assets/windows_voice.ps1')) {
  $tokens=$null; $errors=$null
  [System.Management.Automation.Language.Parser]::ParseFile((Resolve-Path $helper).Path,[ref]$tokens,[ref]$errors) | Out-Null
  if($errors.Count){throw "Invalid PowerShell helper: $helper $errors"}
}
# IBM Plex Sans Thai (OFL); fonts are acquired at build time, not a separate user install.
$fonts=Join-Path (Get-Location) 'assets\fonts'
New-Item -ItemType Directory -Force $fonts | Out-Null
foreach($name in @('IBMPlexSansThai-Regular.ttf','IBMPlexSansThai-Bold.ttf','OFL.txt')) {
  Invoke-WebRequest "https://raw.githubusercontent.com/google/fonts/main/ofl/ibmplexsansthai/$name" -OutFile (Join-Path $fonts $name)
}
$argsPy=@('-m','PyInstaller','--noconfirm','--clean','--onedir','--windowed','--name','PDF_REO_Studio','--icon','assets/app.ico','--add-data','assets;assets')
if (!$CoreOnly) {
  $vendor=Join-Path (Get-Location) 'vendor\tesseract'
  if (!(Test-Path "$vendor\tesseract.exe")) {
    $existing=Join-Path $env:ProgramFiles 'Tesseract-OCR'
    if (!(Test-Path "$existing\tesseract.exe")) {
      $download=Join-Path $env:TEMP 'reo-tesseract-5.5.0.exe'
      Invoke-WebRequest 'https://github.com/tesseract-ocr/tesseract/releases/download/5.5.0/tesseract-ocr-w64-setup-5.5.0.20241111.exe' -OutFile $download
      if ((Get-FileHash $download -Algorithm SHA256).Hash -ne 'F3FC4236425B690C8BE756F35793F77394EE004BE0A6460A440C754D892F68BC') {throw 'Tesseract checksum mismatch'}
      $proc=Start-Process $download -ArgumentList @('/S') -Wait -PassThru
      if ($proc.ExitCode -ne 0) {throw 'Tesseract installer failed; run as administrator or install Tesseract on build PC first.'}
    }
    New-Item -ItemType Directory -Force $vendor | Out-Null
    Copy-Item "$existing\*" $vendor -Recurse -Force
    Get-ChildItem $vendor -Filter 'uninstall*' | Remove-Item -Force
  }
  New-Item -ItemType Directory -Force "$vendor\tessdata" | Out-Null
  foreach($lang in @('tha','eng')) {
    Invoke-WebRequest "https://raw.githubusercontent.com/tesseract-ocr/tessdata_best/main/$lang.traineddata" -OutFile "$vendor\tessdata\$lang.traineddata"
  }
  Run "$vendor\tesseract.exe" @('--tessdata-dir',"$vendor\tessdata",'--list-langs')
  $env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'
  Run $python @('-c','from pythaitts import TTS; import tempfile,os; p=os.path.join(tempfile.gettempdir(),"reo_voice_test.wav"); TTS(pretrained="makham_paradee").tts("สวัสดีค่ะ",filename=p); assert os.path.getsize(p)>44; os.remove(p)')
  $argsPy+=@('--add-data','vendor/tesseract;vendor/tesseract','--collect-all','pythaitts','--collect-all','pythainlp','--collect-all','onnxruntime','--collect-all','soundfile','--collect-all','_soundfile_data','--collect-all','huggingface_hub','--collect-all','fastthaig2p')
}
$argsPy+='app.py'; Run $python $argsPy
# Verify frozen application can start and bundled engine(s) work before publishing.
$testFile=Join-Path $env:TEMP 'reo-frozen-test.txt'; Remove-Item $testFile -ErrorAction SilentlyContinue
$mode=if($CoreOnly){'core'}else{'full'}
$exe=(Resolve-Path 'dist\PDF_REO_Studio\PDF_REO_Studio.exe').Path
$proc=Start-Process $exe -ArgumentList "--self-test $mode `"$testFile`"" -Wait -PassThru
if ($proc.ExitCode -ne 0 -or !(Test-Path $testFile) -or (Get-Content $testFile -Raw) -notmatch '^PASS') { if(Test-Path $testFile){Get-Content $testFile}; throw 'Frozen self-test failed' }
$dist='dist\PDF_REO_Studio'; Copy-Item README_TH.md,THIRD_PARTY.md,RELEASE_030.md,RELEASE_040.md,RELEASE_041.md,RELEASE_042.md,RELEASE_043.md,RELEASE_044.md,RELEASE_045.md,RELEASE_050.md,RELEASE_051.md,UX_AUDIT_50_TH.md,PROJECT_HANDOFF_TH.md "$dist\"; if(Test-Path LICENSE){Copy-Item LICENSE "$dist\"}
& $python -m piplicenses --with-license-file --format=plain | Out-File "$dist\THIRD_PARTY_LICENSES.txt" -Encoding utf8
if ($LASTEXITCODE -ne 0) { throw 'License inventory failed' }
# Include source for review / AGPL compliance support.
$source=@('app.py','engine.py','studio_upgrade.py','polish.py','exports.py','pro_engine.py','pro_ui.py','precision_tools.py','editor_v050.py','tools_v050.py','win_native.py','PROJECT_HANDOFF_TH.md','RELEASE_044.md','RELEASE_045.md','RELEASE_050.md','RELEASE_051.md','UX_AUDIT_50_TH.md','RELEASE_040.md','RELEASE_041.md','RELEASE_042.md','RELEASE_043.md','requirements.txt','requirements-full.txt','README_TH.md','THIRD_PARTY.md','RELEASE_030.md','installer','assets','tests','.github','BUILD_WINDOWS.bat','RUN_DEV.bat'); if(Test-Path LICENSE){$source+='LICENSE'}
Compress-Archive -Path $source -DestinationPath "$dist\source.zip" -Force
$iscc=Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
if (!(Test-Path $iscc)) { $iscc=Join-Path $env:ProgramFiles 'Inno Setup 6\ISCC.exe' }
if (!(Test-Path $iscc)) {throw 'Install Inno Setup 6 on build PC, or use GitHub Actions.'}
Run $iscc @('installer\PDF_REO_Studio.iss',"/DMode=$mode")
Get-ChildItem 'installer\output\*.exe' | ForEach-Object {
  $h=(Get-FileHash $_.FullName -Algorithm SHA256).Hash
  "$h  $($_.Name)"
} | Out-File 'installer\output\SHA256SUMS.txt' -Encoding ascii
Write-Host 'SUCCESS: installer\output\' -ForegroundColor Green
