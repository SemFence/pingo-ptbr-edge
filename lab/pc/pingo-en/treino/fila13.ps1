$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Nota($t){ "$(Get-Date -Format 'dd HH:mm') $t" | Out-File -Append -Encoding ascii fila13.log }
while(-not (Select-String -Path fila12.log -Pattern " fim$" -Quiet)){ Start-Sleep 10 }; Start-Sleep 100
$ps=foreach($n in "r","v"){ if($n -eq "v"){ $env:VOZ="0" }; $p=Start-Process $py -ArgumentList "-u treina2.py --out f_$n --cfg cfg_f$n.json --steps 16000 --so_rec 2000 --mem 0.48" -NoNewWindow -PassThru -RedirectStandardOutput "f_$n.log" -RedirectStandardError "f_$n.err"; $null=$p.Handle; Nota "f_$n $($p.Id)"; $p }
$ps | Wait-Process; Nota "saidas $($ps.ExitCode)"; Nota "fim"
