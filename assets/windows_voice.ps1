param([string]$TextPath,[string]$OutputPath,[int]$Rate=0,[switch]$List)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
 $voices=@($s.GetInstalledVoices() | Where-Object {$_.Enabled -and $_.VoiceInfo.Culture.Name -like 'th-*'})
 if($List){ConvertTo-Json -InputObject @($voices | ForEach-Object {$_.VoiceInfo.Name}) -Compress; exit 0}
 if(!$voices.Count){throw 'No Thai SAPI voice installed. Use bundled Thai voice or install Thai speech in Windows settings.'}
 $s.SelectVoice($voices[0].VoiceInfo.Name); $s.Rate=$Rate
 $s.SetOutputToWaveFile($OutputPath); $s.Speak([IO.File]::ReadAllText($TextPath)); $s.SetOutputToNull()
} finally {$s.Dispose()}
