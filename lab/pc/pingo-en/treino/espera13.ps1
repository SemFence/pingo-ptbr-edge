cd C:\Users\voce\jobs\pingo-en\treino
while(-not ((Test-Path fila13.log) -and (Select-String -Path fila13.log -Pattern " fim$" -Quiet))){ Start-Sleep 15 }
Get-Content fila13.log; Get-Content f_r.log,f_v.log -Tail 2; Get-Content f_r.err,f_v.err -Tail 3
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py voz_e48L.pt f_a=f_a/last.pt f_r=f_r/last.pt f_v=f_v/last.pt 2>&1"
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore so_voc.py f_a f_r f_v 2>&1"
