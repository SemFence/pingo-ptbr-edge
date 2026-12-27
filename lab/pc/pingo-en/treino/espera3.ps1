param([int]$p,[string]$arq,[string]$cmd); cd C:\Users\voce\jobs\pingo-en\treino
while(-not (Test-Path $arq)){ Start-Sleep 10 }
while(-not (Select-String -Path $arq -Pattern "passo`": $p,|FIM" -Quiet)){ Start-Sleep 10 }
cmd /c "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe -X utf8 -W ignore nota3.py $cmd 2>&1"; Get-ChildItem *.log | Where LastWriteTime -gt (Get-Date).AddMinutes(-6) | ForEach-Object { "$($_.Name) $(Get-Content $_ -Tail 1)" }
