# mede.sh VOCODER.pt NAME: synthesizes the 100 test sentences per voice, then WER, DNSMOS and high-band energy (scratch folder in $S)
S=${S:?}; W=${W:?}; PY=~/Projects/fun/pivo-ptbr/.venv-mlx/bin/python; O=$S/out24/$2; H=$(cd "$(dirname "$0")" && pwd); cd "$H"
$PY synth24.py pesos/voz_l64.pt "$1" "$O" --data $S/letras/v2/data2.jsonl --texts $W/edge/manifest.json && $PY para16.py "$O"
u() { uv run --offline --no-project --with speechmos --with onnxruntime --with soundfile --with librosa python -B "$@" 2>&1 | grep -v -i warn; }
(cd $S && $PY $W/score.py "${O}_16k" > "$O.wer" 2>&1) & for v in F_s4 M_sm4; do u ../vocoder-hn/mede_mos.py "$2 $v=${O}_16k/wav/$v/*[05].wav" > "$O.mos_$v" & done; $PY agudos.py "gravacao=$S/out24/real/*.wav" "$2=$O/wav/*/*0.wav"; wait; grep WER "$O.wer" | sed 's/.*out24.//'; tail -1 "$O.mos_F_s4"; tail -1 "$O.mos_M_sm4"
