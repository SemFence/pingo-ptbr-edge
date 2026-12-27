(Get-Process -Id $PID).PriorityClass = 'BelowNormal'; $env:PYTHONUTF8 = "1"; $env:OPENBLAS_NUM_THREADS = "1"; $env:MKL_NUM_THREADS = "1"
Set-Location "$HOME\jobs\pingo-24k"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"
foreach ($s in 'test','val','train') { & $py -u pack24.py "$HOME\jobs\pingo-hn\$s" "$HOME\AI\edge24k\data24\wavs" $s 2>&1 }
