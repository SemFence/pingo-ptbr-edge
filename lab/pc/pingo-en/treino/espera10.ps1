cd C:\Users\voce\jobs\pingo-en\treino
while(-not (Select-String -Path fila10.log -Pattern " fim$" -Quiet)){ Start-Sleep 20 }
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py voz_e48.pt j40L=j40L/last.pt@j40L/leitor.pt j40M=j40M/last.pt@j40M/leitor.pt 2>&1"
