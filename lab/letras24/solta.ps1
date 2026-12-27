$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File $HOME\jobs\pingo-24k\fila24.ps1"; CurrentDirectory = "$HOME\jobs\pingo-24k" }
"fila24 pid $($r.ProcessId) codigo $($r.ReturnValue)"; Start-Sleep 5; Get-Content "$HOME\jobs\pingo-24k\fila24.log"
"ocupada por: " + @(Get-CimInstance Win32_Process -Filter "name='python.exe'" | Where-Object { $_.CommandLine -match 'train\.py --data train --val val --out e\d' }).Count + " processo(s)"
