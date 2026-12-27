# Espera a placa ficar livre (sem encerrar nada de ninguem) e treina as duas etapas do vocoder hn.
Set-Location C:\Users\voce\jobs\pingo-hn
$py = "C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
function Livre { $n = @(Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -match 'voz2\.py' }).Count; $m = [int](nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits); ($n -eq 0) -and ($m -gt 7000) }
$ok = 0; while ($ok -lt 2) { if ((Livre) -and (Select-String -Path prep.log -Pattern 'PREP OK' -Quiet)) { $ok++ } else { $ok = 0 }; Start-Sleep 15 }
"INICIO $(Get-Date)" | Out-File -Append -Encoding ascii fila.log
cmd /c "$py -u train.py --data train --val val --out e1 --steps 20000 --batch 32 --frames 80 --lr 2e-3 >> e1.log 2>&1"
cmd /c "$py -u train.py --data train --val val --out e2 --init e1\final.pt --steps 20000 --batch 32 --frames 80 --lr 5e-4 --gan 1 --pred 0.5 >> e2.log 2>&1"
"ACABOU $(Get-Date)" | Out-File -Append -Encoding ascii fila.log
