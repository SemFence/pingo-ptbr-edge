param([int]$Steps, [string]$Groups)
$env:PYTHONUTF8 = "1"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"; Set-Location "$HOME\jobs\pingo-letras"
foreach ($g in $Groups.Split("/")) {
  $ps = foreach ($n in $g.Split("+")) { $p = Start-Process $py -ArgumentList "-u", "train_pc.py", ".", $n, $Steps -NoNewWindow -PassThru -RedirectStandardOutput "$n.log" -RedirectStandardError "$n.err"; $null = $p.Handle; $p }
  $ps | Wait-Process
  foreach ($n in $g.Split("+")) { Get-Content "$n.log" -Encoding UTF8 -Tail 2; Get-Content "$n.err" -Tail 3 }
}
