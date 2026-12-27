$env:PYTHONUTF8 = "1"; $env:HF_HUB_OFFLINE = "1"; $env:PYTHONWARNINGS = "ignore"; Set-Location C:\Users\voce\jobs\pingo-en\treino; tar -xzf ..\avc.tgz -C aval; $py = "C:\Users\voce\AI\envs\qwen3-tts\Scripts\python.exe"
cmd /c "$py -u avalia_wavs.py aval/texto100.txt  aval/e48_c_texto  aval/e96_c_texto 2> avc.err"; if($LASTEXITCODE){ Get-Content avc.err -Tail 8 }
cmd /c "$py -u avalia_wavs.py aval/texto5.txt aval/lista_e48 aval/lista_e96 2> avc5.err"; if($LASTEXITCODE){ Get-Content avc5.err -Tail 8 }
cmd /c "$py -u utmos_dir.py aval/e48_c_texto aval/e96_c_texto aval/lista_e48 aval/lista_e96 2> utc.err"; if($LASTEXITCODE){ Get-Content utc.err -Tail 5 }
