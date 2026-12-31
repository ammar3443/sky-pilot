# Makes the spoken cockpit warnings with the Windows voice (run once; writes into assets/)
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$lines = @{ pullup = 'Terrain! Terrain! Pull up! Pull up!'; stall = 'Stall! Stall!'; gear = 'Too low. Gear.'; bank = 'Bank angle!'; sink = 'Sink rate!'; overspeed = 'Overspeed!'
  traffic = 'Traffic! Traffic!'; cleared = 'Sky Pilot one, you are cleared for take off. Have a good flight!'
  raid = 'Warning! Enemy fighters are coming!'
  mayday = 'Mayday! Mayday! The plane is damaged. Land carefully!'
  c100 = 'One hundred'; c50 = 'Fifty'; c30 = 'Thirty'; c20 = 'Twenty'; c10 = 'Ten' }
foreach ($k in $lines.Keys) {
  $s.Rate = 2; $s.Volume = 100
  $s.SetOutputToWaveFile((Join-Path $PSScriptRoot "assets\say_$k.wav"), $f)
  $s.Speak($lines[$k])
}
$s.Dispose()
