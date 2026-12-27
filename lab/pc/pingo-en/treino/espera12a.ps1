cd C:\Users\voce\jobs\pingo-en\treino
while(-not (Select-String -Path fila12.log -Pattern "par a c pronto" -Quiet)){ Start-Sleep 15 }
Get-Content fila12.log; Get-Content f_a.log,f_c.log -Tail 2; Get-Content f_a.err,f_c.err -Tail 2
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py voz_e48L.pt h40=v2_h40/last.pt f_a=f_a/last.pt f_c=f_c/last.pt 2>&1"
