# stops only this job's own scripts
Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq "powershell.exe" -and $_.CommandLine -match "pingo-letras\\run") -or ($_.Name -eq "python.exe" -and $_.CommandLine -match "(train_pc|voz2?)\.py") } | ForEach-Object { "parando $($_.ProcessId) $($_.CommandLine)"; Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep 2; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv,noheader
