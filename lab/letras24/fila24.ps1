# Waits for the pingo-hn queue (another session) to leave the GPU, then: letters 64 + vocoder stage 1 together, predicted features, vocoder stage 2.
$env:PYTHONUTF8 = "1"; Set-Location "$HOME\jobs\pingo-24k"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"; $log = "fila24.log"
function Say($t) { "$(Get-Date -Format 'HH:mm:ss') $t" | Out-File -Append -Encoding ascii $log }
function Busy { @(Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -match 'train\.py --data train --val val --out e\d' }).Count }
function Go($name, $line) { $p = Start-Process $py -ArgumentList $line -NoNewWindow -PassThru -RedirectStandardOutput "$name.log" -RedirectStandardError "$name.err"; $null = $p.Handle; Say "inicio $name pid $($p.Id)"; $p }
Say "esperando a fila do pingo-hn"; $free = 0; while ($free -lt 3) { if (Busy) { $free = 0 } else { $free++ }; Start-Sleep 20 }
$a = Go "voz_letras24" "-u voz24.py letras24 --enc sep --width 64 --aux 0.5 --pre 20000 --batch 64 --lr 1e-3 --steps 14000 --q4 3000"
$b = Go "v1" "-u train.py --data train --val val --out v1 --steps 20000 --batch 32 --frames 80 --lr 2e-3 --mem 0.65"
$a, $b | Wait-Process; Say "fim etapa 1: letras $($a.ExitCode) vocoder $($b.ExitCode)"
$c = Go "pred24" "-u pred24.py voz_letras24.pt"; $c | Wait-Process; Say "fim pred24 $($c.ExitCode)"
$d = Go "v2" "-u train.py --data train --val val --out v2 --init v1/final.pt --steps 14000 --batch 32 --frames 80 --lr 5e-4 --gan 1 --pred 0.5 --mem 0.85"; $d | Wait-Process; Say "ACABOU $($d.ExitCode)"
