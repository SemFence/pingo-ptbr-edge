$env:PYTHONUTF8 = "1"; $env:HF_HUB_OFFLINE = "1"; $env:PYTHONWARNINGS = "ignore"; Set-Location C:\Users\voce\jobs\pingo-en\treino; $py = "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe"
foreach($l in "voz_e48.pt h24b/final.pt e48","voz_e96.pt h24b/final.pt e96","real real original"){ $n = $l.Split(" ")[2]; cmd /c "$py -u avalia_en.py $l > av_$n.log 2> av_$n.err"; if($LASTEXITCODE){ Get-Content "av_$n.err" -Tail 5 }; Get-Content "av_$n.log" -Tail 1 }
cmd /c "$py -u utmos_dir.py aval/original aval/e48 aval/e96 2> ut.err"; if($LASTEXITCODE){ Get-Content ut.err -Tail 5 }
