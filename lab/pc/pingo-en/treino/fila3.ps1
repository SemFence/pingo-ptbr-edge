$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Go($n,$l){ $p = Start-Process $py -ArgumentList $l -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) $n $($p.Id)" | Out-File -Append -Encoding ascii fila3.log; $p | Wait-Process; "$(Get-Date -Format HH:mm) fim $n $($p.ExitCode)" | Out-File -Append -Encoding ascii fila3.log }
Go "v2_h80" "-u treina2.py --out v2_h80 --cfg cfg_h80.json --steps 24000 --so_rec 2000 --mem 0.47"
