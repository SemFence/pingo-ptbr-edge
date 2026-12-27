# English: phonemes -> voice in two widths + vocoder fine-tuned from the Portuguese one (stage 1), then predicted features and stage 2.
$env:PYTHONUTF8 = "1"; Set-Location "$HOME\jobs\pingo-en\treino"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"; $log = "fila_en.log"
function Say($t) { "$(Get-Date -Format 'HH:mm:ss') $t" | Out-File -Append -Encoding ascii $log }
function Go($name, $line) { $p = Start-Process $py -ArgumentList $line -NoNewWindow -PassThru -RedirectStandardOutput "$name.log" -RedirectStandardError "$name.err"; $null = $p.Handle; Say "inicio $name pid $($p.Id)"; $p }
$v = "--enc sep --batch 64 --lr 1e-3 --steps 14000 --q4 3000"; $env:PARTE = "3"
$ps = @((Go "voz_e48" "-u voz_en.py e48 --width 48 $v"), (Go "voz_e96" "-u voz_en.py e96 --width 96 $v"), (Go "h24a" "-u train.py --data train --val val --out h24a --c 24 --init voc_11.pt --steps 5000 --batch 32 --frames 80 --lr 1e-3 --mem 0.33")); $ps | Wait-Process; Say "LOTE1 $($ps.ExitCode)"
$p = Go "pred24" "-u pred24.py voz_e48.pt"; $p | Wait-Process; Say "PRED $($p.ExitCode)"
$p = Go "h24b" "-u train.py --data train --val val --out h24b --c 24 --init h24a/final.pt --steps 6000 --batch 32 --frames 80 --lr 5e-4 --gan 1 --pred 0.5 --mem 0.85"; $p | Wait-Process; Say "ACABOU $($p.ExitCode)"
