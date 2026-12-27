# Size sweep: letters in several widths (three at a time), then smaller vocoders (stage 1 together, stage 2 one by one).
$env:PYTHONUTF8 = "1"; Set-Location "$HOME\jobs\pingo-24k"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"; $log = "varre.log"
function Say($t) { "$(Get-Date -Format 'HH:mm:ss') $t" | Out-File -Append -Encoding ascii $log }
function Go($name, $line) { $p = Start-Process $py -ArgumentList $line -NoNewWindow -PassThru -RedirectStandardOutput "$name.log" -RedirectStandardError "$name.err"; $null = $p.Handle; Say "inicio $name pid $($p.Id)"; $p }
$v = "--enc sep --aux 0.5 --pre 20000 --batch 64 --lr 1e-3 --steps 14000 --q4 3000"
$ps = @((Go "voz_l48" "-u voz24.py l48 --width 48 $v"), (Go "voz_l40" "-u voz24.py l40 --width 40 --layers 8 --ff 60 --dur 32 $v"), (Go "voz_l32" "-u voz24.py l32 --width 32 --layers 8 --dur 32 $v")); $ps | Wait-Process; Say "LOTE1 $($ps.ExitCode)"
$ps = @((Go "voz_l32m" "-u voz24.py l32m --width 32 --layers 8 --ff 48 --dur 32 $v"), (Go "voz_l24g" "-u voz24.py l24g --width 24 --layers 12 --ff 48 --dur 32 $v"), (Go "voz_l24" "-u voz24.py l24 --width 24 --layers 8 --ff 48 --dur 32 $v")); $ps | Wait-Process; Say "LOTE2 $($ps.ExitCode)"
$env:PARTE = "3"
$ps = foreach ($c in 32, 24, 16) { Go "w${c}a" "-u train.py --data train --val val --out w${c}a --c $c --steps 12000 --batch 32 --frames 80 --lr 2e-3 --mem 0.3" }; $ps | Wait-Process; Say "VOC1 $($ps.ExitCode)"
foreach ($c in 32, 24, 16) { $p = Go "w${c}b" "-u train.py --data train --val val --out w${c}b --c $c --init w${c}a/final.pt --steps 6000 --batch 32 --frames 80 --lr 5e-4 --gan 1 --pred 0.5 --mem 0.85"; $p | Wait-Process; Say "VOC2_$c $($p.ExitCode)" }
Say "ACABOU"
