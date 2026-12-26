$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Go($n,$l){ $p = Start-Process $py -ArgumentList $l -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) $n $($p.Id)" | Out-File -Append -Encoding ascii fila6.log; $p | Wait-Process; "$(Get-Date -Format HH:mm) fim $n $($p.ExitCode)" | Out-File -Append -Encoding ascii fila6.log }
[IO.File]::WriteAllText("$pwd\cfg_h40.json",'{"c":40,"e":80,"blocks":3,"k":5}')
while(-not (Test-Path v2_h80\final.pt)){ Start-Sleep 5 }
Go "v2_h40" "-u treina2.py --out v2_h40 --cfg cfg_h40.json --steps 20000 --so_rec 2000 --mem 0.35"
if(Test-Path v2_h40\final.pt){ Go "j40" "-u treina3.py --out j40 --cfg cfg_h40.json --leitor voz_e48.pt --junto v2_h40/last.pt --steps 24000 --lr 7e-4 --mem 0.6" }
