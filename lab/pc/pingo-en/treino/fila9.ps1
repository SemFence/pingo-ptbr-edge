$env:PYTHONUTF8="1"; $env:PARTE="1"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Nota($t){ "$(Get-Date -Format 'dd HH:mm') $t" | Out-File -Append -Encoding ascii fila9.log }
$ate=[datetime](Get-Content volta.txt); Nota "esperando ate $ate"; while((Get-Date) -lt $ate){ Start-Sleep 20 }
foreach($x in @(@("j40L","voz_e48L.pt"),@("j64","voz_e64.pt"))){ $n=$x[0]; Nota "$n comecou"
  $p=Start-Process $py -ArgumentList "-u treina3.py --out $n --cfg cfg_h40.json --leitor $($x[1]) --junto v2_h40/last.pt --steps 24000 --lr 7e-4 --wf 2 --mem 0.9" -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null=$p.Handle; $p | Wait-Process; Nota "$n saiu $($p.ExitCode)" }
Nota "fim"
