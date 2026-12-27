$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{ CommandLine = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File $HOME\jobs\pingo-24k\avalia.ps1"; CurrentDirectory = "$HOME\jobs\pingo-24k" }
"avalia pid $($r.ProcessId) codigo $($r.ReturnValue)"; Start-Sleep 5; Get-Content "$HOME\jobs\pingo-24k\avalia.log"
