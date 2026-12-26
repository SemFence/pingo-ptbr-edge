foreach ($n in 'w32a','w24a','w16a') { "== $n"; $f=[IO.File]::Open("C:\Users\voce\jobs\pingo-24k\$n.log",'Open','Read','ReadWrite'); $r=New-Object IO.StreamReader($f); ($r.ReadToEnd() -split "`n" | where { $_ } | select -First 1 -Last 0); $f.Position=0; $r.DiscardBufferedData(); ($r.ReadToEnd() -split "`n" | where { $_ } | select -Last 2); $r.Close() }
Get-Date -Format HH:mm:ss
Get-Item C:\Users\voce\jobs\pingo-24k\w*a\last.pt | select FullName,LastWriteTime | ft -AutoSize
