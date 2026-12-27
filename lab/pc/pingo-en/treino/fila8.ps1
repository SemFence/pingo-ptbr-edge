$env:PYTHONUTF8="1"; $env:PARTE="1"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Go($n,$l){ $p = Start-Process $py -ArgumentList $l -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; "$(Get-Date -Format HH:mm) $n $($p.Id)" | Out-File -Append -Encoding ascii fila8.log; $p }
$v="--enc sep --batch 64 --lr 1e-3 --steps 40000 --q4 8000"
$ps=@((Go "voz_e48L" "-u voz_en.py e48L --width 48 $v"),(Go "voz_e64" "-u voz_en.py e64 --width 64 $v")); $ps | Wait-Process; "$(Get-Date -Format HH:mm) leitores $($ps.ExitCode)" | Out-File -Append -Encoding ascii fila8.log
Go "j40L" "-u treina3.py --out j40L --cfg cfg_h40.json --leitor voz_e48L.pt --junto v2_h40/last.pt --steps 24000 --lr 7e-4 --wf 2 --mem 0.48" | Out-Null
$p=Go "j64" "-u treina3.py --out j64 --cfg cfg_h40.json --leitor voz_e64.pt --junto v2_h40/last.pt --steps 24000 --lr 7e-4 --wf 2 --mem 0.48"; $p | Wait-Process; "$(Get-Date -Format HH:mm) fim" | Out-File -Append -Encoding ascii fila8.log
