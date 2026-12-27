cd C:\Users\voce\jobs\pingo-en\treino
while(-not (Select-String -Path fila11.log -Pattern " fim$" -Quiet)){ Start-Sleep 15 }
Get-Content fila11.log; Get-Content f_a.log,f_b.log,f_c.log,f_d.log -Tail 2; Get-Content f_a.err,f_b.err,f_c.err,f_d.err -Tail 2
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py voz_e48L.pt h40=v2_h40/last.pt f_a=f_a/last.pt f_b=f_b/last.pt f_c=f_c/last.pt f_d=f_d/last.pt 2>&1"
