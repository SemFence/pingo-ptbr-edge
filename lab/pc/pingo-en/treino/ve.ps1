$env:PYTHONUTF8="1"; cd C:\Users\voce\jobs\pingo-en\treino
foreach($f in "v2_h24","v2_h40","v2_h80","j80"){ if(Test-Path "$f.log"){ "$f " + (Get-Content "$f.log" -Tail 1) }; if((Test-Path "$f.err") -and (Get-Item "$f.err").Length){ "ERR $f"; Get-Content "$f.err" -Tail 3 } }
Get-Content fila4.log,fila5.log -ErrorAction SilentlyContinue
$l=@("-X","utf8","-W","ignore","nota3.py","voz_e48.pt"); if(Test-Path v2_h24\last.pt){ $l+="h24=v2_h24/last.pt" }; if(Test-Path v2_h80\last.pt){ $l+="h80=v2_h80/last.pt" }
& C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe @l
