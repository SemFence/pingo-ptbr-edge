$q = Get-CimInstance Win32_Process -Filter "name='powershell.exe'" | Where-Object { $_.CommandLine -match 'pingo-hn\\fila\.ps1' }
foreach ($p in $q) { "encerrando a minha fila antiga: $($p.ProcessId) $($p.CommandLine)"; Stop-Process -Id $p.ProcessId }
"python em uso: " + @(Get-CimInstance Win32_Process -Filter "name='python.exe'").Count
$n = (Get-Item C:\Users\voce\jobs\pingo-hn\train\pcm.s16).Length; $f = (Get-Item C:\Users\voce\jobs\pingo-hn\train\real.f16).Length; "pcm $n esperado $($f / 40 * 320)"
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\Users\voce\jobs\pingo-hn\fila2.ps1"; CurrentDirectory = "C:\Users\voce\jobs\pingo-hn" }; "fila2 pid $($r.ProcessId) codigo $($r.ReturnValue)"
Start-Sleep 60; Get-Content C:\Users\voce\jobs\pingo-hn\e1.log -Tail 6; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv
