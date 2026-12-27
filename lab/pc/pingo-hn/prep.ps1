Set-Location C:\Users\voce\jobs\pingo-hn
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'
$py = "C:\Users\voce\AI\envs\cuda\Scripts\python.exe"; $w = "C:\Users\voce\AI\edge24k\data24\wavs"
foreach ($s in 'test','val','train') { if (-not (Test-Path "$s\pcm.s16")) { & $py -u pack_pcm.py $s $w 3 *>> prep.log } }
"PREP OK" | Out-File -Append -Encoding ascii prep.log
