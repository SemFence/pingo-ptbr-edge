$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Go($m){ $p = Start-Process $py -ArgumentList "-u treina3.py --out j24 --cfg cfg_h24.json --leitor voz_e48.pt --junto v2_h24/last.pt --steps 24000 --lr 7e-4 --mem $m" -NoNewWindow -PassThru -RedirectStandardOutput "j24.log" -RedirectStandardError "j24.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) j24 mem $m $($p.Id)" | Out-File -Append -Encoding ascii fila7.log; $p | Wait-Process; "$(Get-Date -Format HH:mm) fim $($p.ExitCode)" | Out-File -Append -Encoding ascii fila7.log }
while(-not (Test-Path v2_h24\final.pt)){ Start-Sleep 5 }
Go 0.38
if(-not (Test-Path j24\final.pt)){ while(-not (Test-Path j40\final.pt)){ Start-Sleep 20 }; Go 0.6 }
