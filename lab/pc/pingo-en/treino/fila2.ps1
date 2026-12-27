$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
$ps = foreach($t in "ist","hn"){ $p = Start-Process $py -ArgumentList "-u treina2.py --out v2_$t --cfg cfg_$t.json --steps 24000 --so_rec 2000 --mem 0.47" -NoNewWindow -PassThru -RedirectStandardOutput "v2_$t.log" -RedirectStandardError "v2_$t.err"; $null=$p.Handle; "$t $($p.Id)" | Out-File -Append -Encoding ascii fila2.log; $p }
$ps | Wait-Process; "ACABOU $($ps.ExitCode)" | Out-File -Append -Encoding ascii fila2.log
