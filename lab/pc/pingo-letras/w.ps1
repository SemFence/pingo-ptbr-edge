Set-Location "$HOME\AI\edge24k\data24"
Get-ChildItem wavs | Select-Object -First 3 | ForEach-Object { "$($_.Name) $($_.Length)" }; "wavs: " + (Get-ChildItem wavs -Recurse -File).Count; Get-Content meta.json -TotalCount 3 | ForEach-Object { $_.Substring(0, [Math]::Min(300, $_.Length)) }
Get-Content manifest_train.jsonl -TotalCount 1 | ForEach-Object { $_.Substring(0, [Math]::Min(500, $_.Length)) }
Set-Location "$HOME\jobs\pingo-hn"; Get-ChildItem train, val, test -File | ForEach-Object { "$($_.Directory.Name)\$($_.Name) $($_.Length)" }; Get-Content prep.ps1; (Get-Content train\meta.json -Raw).Substring(0, 160)
$o = Get-CimInstance Win32_OperatingSystem; "RAM livre {0:n1} GB" -f ($o.FreePhysicalMemory/1MB); "disco {0:n0} GB" -f ((Get-PSDrive C).Free/1GB)
