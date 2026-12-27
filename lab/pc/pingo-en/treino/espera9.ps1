cd C:\Users\voce\jobs\pingo-en\treino
while(-not (Select-String -Path fila9.log -Pattern " fim$" -Quiet)){ Start-Sleep 20 }
Get-Content fila9.log; Get-Content j40L.log -Tail 1; Get-Content j64.log -Tail 1; Get-Content j40L.err,j64.err -Tail 3
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py voz_e48.pt j40=j40/last.pt@j40/leitor.pt j40L=j40L/last.pt@j40L/leitor.pt j64=j64/last.pt@j64/leitor.pt 2>&1"
