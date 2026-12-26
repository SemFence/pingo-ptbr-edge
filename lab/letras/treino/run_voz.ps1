param([string]$Groups)
$env:PYTHONUTF8 = "1"; $py = "$HOME\AI\envs\cuda\Scripts\python.exe"; Set-Location "$HOME\jobs\pingo-letras"
$cfg = @{ simples64 = "--enc sep --width 64 --aux 0.5 --pre 20000"; simples48 = "--enc sep --width 48 --aux 0.5 --pre 20000"; letras64 = "--width 64 --aux 0.5 --pre 20000"; fonemas64 = "--width 64 --modo fonemas"; simples40 = "--enc sep --width 40 --aux 0.5 --pre 20000"; simples48f = "--enc sep --width 48 --layers 9 --aux 0.5 --pre 20000"; simples32 = "--enc sep --width 32 --layers 8 --aux 0.5 --pre 20000" }
foreach ($g in $Groups.Split("/")) {
  $ps = foreach ($n in $g.Split("+")) { $p = Start-Process $py -ArgumentList "-u voz2.py $n $($cfg[$n]) --batch 64 --lr 1e-3 --steps 14000 --q4 3000" -NoNewWindow -PassThru -RedirectStandardOutput "voz_$n.log" -RedirectStandardError "voz_$n.err"; $null = $p.Handle; $p }
  $ps | Wait-Process
  foreach ($n in $g.Split("+")) { Get-Content "voz_$n.log" -Encoding UTF8 -Tail 2; Get-Content "voz_$n.err" -Tail 3 }
}
