$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
[IO.File]::WriteAllText("$pwd\cfg_h24.json",'{"c":24,"e":48,"blocks":3,"k":5}'); [IO.File]::WriteAllText("$pwd\cfg_h40.json",'{"c":40,"e":80,"blocks":3,"k":5}')
function Go($n,$l){ $p = Start-Process $py -ArgumentList $l -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) $n $($p.Id)" | Out-File -Append -Encoding ascii fila5.log; $p | Wait-Process; "$(Get-Date -Format HH:mm) fim $n $($p.ExitCode)" | Out-File -Append -Encoding ascii fila5.log }
Go "v2_h24" "-u treina2.py --out v2_h24 --cfg cfg_h24.json --init h24a/final.pt --steps 20000 --so_rec 500 --mem 0.35"
Go "v2_h40" "-u treina2.py --out v2_h40 --cfg cfg_h40.json --steps 20000 --so_rec 2000 --mem 0.35"
