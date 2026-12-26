(Get-Process -Id $PID).PriorityClass = 'BelowNormal'; $env:PYTHONUTF8 = "1"; $env:OMP_NUM_THREADS = "4"; $env:CUDA_VISIBLE_DEVICES = "-1"
Set-Location "$HOME\jobs\pingo-24k"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"
& $py -u train.py --data val --val val --out smoke --steps 2 --batch 2 --frames 40 --every 1000 --device cpu --gan 1 --pred 0.5 2>&1 | ForEach-Object { "$_" } | Select-Object -Last 8
Get-ChildItem train, val -File | ForEach-Object { "$($_.Directory.Name)\$($_.Name) $($_.Length)" }
Get-Date; Get-Content ..\pingo-hn\e2.log -Tail 1; Get-Content ..\pingo-hn\fila.log; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
