$env:PYTHONUTF8="1"; $env:PARTE="3"; cd C:\Users\voce\jobs\pingo-en\treino; $py="C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
cmd /c "$py -u pred2.py voz_e96.pt pred96 2>&1"
[IO.File]::WriteAllText("$pwd\cfg_ist.json",'{"tipo":"ist","c":96,"e":192,"blocks":3,"k":5}'); [IO.File]::WriteAllText("$pwd\cfg_hn.json",'{"c":96,"e":192,"blocks":4,"k":5,"harm":48,"noise":40}')
foreach($t in "ist","hn"){ cmd /c "$py -u treina2.py --out teste_$t --cfg cfg_$t.json --steps 250 --so_rec 60 --every 100 2>&1" }
