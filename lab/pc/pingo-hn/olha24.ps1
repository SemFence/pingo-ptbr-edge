Get-Date
Get-Process python -ErrorAction SilentlyContinue | select Id,StartTime,CPU,@{n='MB';e={[int]($_.WorkingSet64/1MB)}} | ft -AutoSize
Get-ChildItem C:\Users\voce\jobs\pingo-24k -Recurse -File | where { $_.LastWriteTime -gt (Get-Date).AddMinutes(-45) } | sort LastWriteTime | select -Last 15 FullName,Length,LastWriteTime | ft -AutoSize -Wrap
foreach ($n in 'voz_l48','voz_l40','voz_l32','voz_l32m','voz_l24g','voz_l24') { "== $n"; Get-Content "C:\Users\voce\jobs\pingo-24k\$n.log" -Tail 2 -Encoding UTF8 }
nvidia-smi --query-gpu=memory.used,memory.total,utilization.gpu,power.draw --format=csv,noheader
(Get-Counter '\GPU Adapter Memory(*)\Shared Usage').CounterSamples | sort CookedValue | select -Last 1 | % { "memoria compartilhada MB: " + [int]($_.CookedValue/1MB) }
