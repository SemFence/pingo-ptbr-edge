$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Go($n,$l){ $p = Start-Process $py -ArgumentList $l -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) $n $($p.Id)" | Out-File -Append -Encoding ascii fila4.log; $p }
while(-not (Test-Path v2_h80\final.pt)){ Start-Sleep 10 }
(Go "j80" "-u treina3.py --out j80 --cfg cfg_h80.json --leitor voz_e48.pt --junto v2_h80/last.pt --steps 24000 --lr 7e-4 --mem 0.6") | Wait-Process; "$(Get-Date -Format HH:mm) fim" | Out-File -Append -Encoding ascii fila4.log
