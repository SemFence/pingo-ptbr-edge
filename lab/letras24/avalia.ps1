# Scores the sweep as it goes: letters x current vocoder once stage 1 of the small vocoders is over, then each small vocoder as it finishes.
$env:PYTHONUTF8 = "1"; Set-Location "$HOME\jobs\pingo-24k"; $py = "$HOME\AI\envs\qwen3-tts\Scripts\python.exe"; $L = "l64,l48,l40,l32,l32m,l24g,l24"
function Say($t) { "$(Get-Date -Format 'HH:mm:ss') $t" | Out-File -Append -Encoding ascii avalia.log }
function Espera($t) { while (-not (Select-String -Path varre.log -Pattern "$t" -Quiet)) { Start-Sleep 15 } }
function Mede($v) { $p = Start-Process $py -ArgumentList "-u avalia.py $L $v" -NoNewWindow -PassThru -RedirectStandardOutput "aval_$v.log" -RedirectStandardError "aval_$v.err"; $null = $p.Handle; $p | Wait-Process; Say "MEDIDO_$v $($p.ExitCode)" }
Say "esperando"; Espera "VOC1"; Mede "36"
$c = 32; foreach ($v in "18", "11", "06") { Espera "VOC2_$c "; Copy-Item "w${c}b\final.pt" "voc_$v.pt"; Mede $v; $c -= 8 }
Say "PRONTO"
