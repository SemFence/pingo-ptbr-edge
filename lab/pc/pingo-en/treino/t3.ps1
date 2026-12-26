$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
cmd /c "$py -u treina3.py --out teste_j --cfg cfg_hn.json --leitor voz_e48.pt --junto v2_hn/last.pt --steps 120 --every 60 --mem 0.33 2>&1"
