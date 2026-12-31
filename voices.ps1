# Speaks all lines with the Windows voices into a folder; radio.py then makes them sound like a military radio.
param([string]$Out)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $type) { $t = $asTask.MakeGenericMethod($type).Invoke($null, @($op)); $t.Wait(); $t.Result }
$s = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$voices = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices
# name = who | how fast | words.   C: Command (deep), P: pilot, T: the control tower, like at a real airport (quick and calm), W: the plane's own warnings
$lines = [ordered]@{
  pullup = 'W|1.25|Terrain! Pull up! Pull up!'; stall = 'W|1.25|Stall! Stall! Nose down!'; gear = 'W|1.2|Check gear! Check gear!'; bank = 'W|1.2|Bank angle! Level out!'
  sink = 'W|1.2|Sink rate! Ease up!'; overspeed = 'W|1.2|Overspeed! Throttle back!'; traffic = 'W|1.2|Traffic! Traffic! Break off!'
  c100 = 'W|1.1|One hundred'; c50 = 'W|1.1|Fifty'; c30 = 'W|1.1|Thirty'; c20 = 'W|1.1|Twenty'; c10 = 'W|1.1|Ten'
  cleared = 'T|1.3|Sky Pilot One, Sky Island Tower. Wind calm. Runway three six. Cleared for takeoff.'
  mayday = 'P|1.25|Mayday! Mayday! Mayday! We have taken heavy damage! Get her down, pilot!'
  raid = 'C|1.15|All stations, all stations. Bandits inbound! Scramble! Scramble! Weapons free!'
  war = 'C|1.1|Sky Pilot One, this is Command. Three enemy bases on the island. Take them out, and protect our base. You are cleared hot. Good luck, soldier.'
  bandits = 'C|1.15|Bandits inbound! Enemy bombers heading for our base. All fighters, intercept!'
  kill1 = 'P|1.2|Splash one! Good kill, good kill!'; kill2 = 'P|1.2|Target destroyed! Nice shooting, sir!'; kill3 = 'P|1.2|Bandit down! He is out of the fight!'; kill4 = 'C|1.15|Confirmed kill. Outstanding work, pilot.'
  fox = 'P|1.3|Fox two! Fox two!'; bombs = 'P|1.25|Bombs away!'; guns = 'P|1.3|Guns, guns, guns!'; lock = 'P|1.25|Good tone. Target locked.'
  hit = 'P|1.3|I am hit! I am hit! Taking fire!'; base = 'C|1.2|Command to all units! Our base is under attack! Return to base, now!'
  enemybase = 'C|1.1|Direct hit! Enemy base destroyed. Outstanding, pilot. Move to the next target.'
  win = 'C|1.05|All units, this is Command. All enemy bases are destroyed. Mission accomplished. Come on home, heroes.'
  lose = 'C|1.0|All units, fall back. Our base is gone. We will fight another day.'
  wing = 'P|1.2|Viper flight, on your wing, sir. Lead the way!'; lostwing = 'P|1.25|Viper is hit! He has ejected. Good chute, good chute!'
  flak = 'P|1.25|Triple A! Ground fire! Break, break!'; civil = 'C|1.25|Cease fire! Cease fire! That was a civilian aircraft! All passengers are safe.'
  clear = 'C|1.1|Skies are clear. All bandits down. Fine work, Sky Pilot One.'; repair = 'C|1.15|Ground crew has you fixed up. You are good to go, pilot.'
  airborne = 'T|1.3|Sky Pilot One, Sky Island Tower. Airborne, time zero five. Climb and maintain. Contact departure. Good day.'
  approach = 'T|1.3|Sky Pilot One, Approach. Radar contact. Descend, and join final. Expect the visual.'
  final = 'T|1.3|Sky Pilot One, Tower. Wind, zero niner zero at five. Runway in sight. Cleared to land.'
  welcome = 'T|1.3|Sky Pilot One, Tower. Good landing, sir. Exit when able. Taxi to gate one.'
  landed = 'T|1.3|Sky Pilot One, Tower. Good landing, sir. Exit when able, and park on the ramp.'
  broken = 'T|1.3|Sky Pilot One, Tower. We see damage on your aircraft! All runways are yours. Say intentions.'
  help = 'T|1.3|Emergency! Emergency! Aircraft down! Crash trucks, roll, roll, roll!'
  boat = 'T|1.3|Aircraft in the water! Coast guard, launch, launch! Hold on, Sky Pilot One. Rescue is inbound.'
  fixed = 'T|1.3|Sky Pilot One, Ground. Repairs complete. Your aircraft is good to go.'
  gate = 'T|1.3|Sky Pilot One, Ground. On blocks at gate one. Shut down engines. Good day, sir.'
  push = 'T|1.3|Sky Pilot One, Ground. Pushback approved. Taxi to runway three six. Hold short.'
  dark = 'C|1.12|Sky Pilot One, Mission Control. You are leaving the sky. Keep her nose up, and give her full power!'
  space = 'C|1.12|Mission Control to Sky Pilot One. You are in orbit. Welcome to space, commander.'
  moon = 'C|1.12|Sky Pilot One has landed! Boots on the ground. Outstanding, commander!'
  planet1 = 'C|1.12|Mission Control. We have a visual on a new planet. Outstanding, commander!'
  planet2 = 'C|1.12|Roger that, Sky Pilot One. New planet on the scope. Beautiful work!'
  ufo = 'C|1.25|Uh, Mission Control. What was that? Unidentified object at your twelve o clock!'
  hot = 'C|1.25|Heat warning! Heat warning! You are too close to the sun! Turn around!'
  alldone = 'C|1.12|All stations, this is Mission Control. Every planet visited! You are a legend, commander.'
  reentry = 'C|1.12|Mission Control. Heat shield is holding. Bring her home, commander.'
  station = 'C|1.12|Space station to Sky Pilot One. Good to see you, commander. Come on in.' }
foreach ($k in $lines.Keys) {
  $who, $rate, $words = $lines[$k].Split('|')
  $want = if ($who -eq 'P') { 'Richard' } else { 'Mark' }
  $v = $voices | Where-Object { $_.DisplayName -like "*$want*" } | Select-Object -First 1
  if (-not $v) { $v = $voices | Where-Object { $_.Gender -eq 'Male' } | Select-Object -First 1 }
  $s.Voice = $v
  $pitch = if ($who -eq 'P') { -4 } elseif ($who -eq 'T') { -7 } else { -12 }
  # nobody talks in one flat line: each part of a sentence gets its own speed and height, and a very short breath
  $n = 0; $say = ''
  foreach ($part in [regex]::Matches($words, '[^,.!?]+[,.!?]*')) {
    $up = @(2, -3, 1, -5, 3, -2)[$n % 6]; $quick = [double]$rate * @(1.0, 1.08, .97, 1.05, 1.1, .98)[$n % 6]; $n++
    $say += "<prosody rate='$($quick.ToString([cultureinfo]::InvariantCulture))' pitch='$($pitch + $up)%' volume='100'>$($part.Value.Trim())</prosody><break time='$(if ($who -eq 'W') { 60 } else { 90 })ms'/>"
  }
  $ssml = "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='$($v.Language)'>$say</speak>"
  $stream = Wait-Op ($s.SynthesizeSsmlToStreamAsync($ssml)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
  $r = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
  $null = Wait-Op ($r.LoadAsync([uint32]$stream.Size)) ([uint32])
  $bytes = New-Object byte[] $stream.Size
  $r.ReadBytes($bytes)
  [IO.File]::WriteAllBytes((Join-Path $Out "$who-$k.wav"), $bytes)
}
