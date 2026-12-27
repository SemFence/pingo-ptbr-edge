$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File $HOME\jobs\pingo-en\treino\fila_en.ps1"; CurrentDirectory = "$HOME\jobs\pingo-en\treino" }
"fila pid $($r.ProcessId) codigo $($r.ReturnValue)"
