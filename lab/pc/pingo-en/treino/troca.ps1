cd C:\Users\voce\jobs\pingo-en\treino
$x = Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like "*treina2.py --out v2_ist *" }; $x | ForEach-Object { "paro $($_.ProcessId)"; Stop-Process -Id $_.ProcessId -Force }
[IO.File]::WriteAllText("$pwd\cfg_h80.json",'{"c":80,"e":160,"blocks":4,"k":5,"harm":48,"noise":40}')
