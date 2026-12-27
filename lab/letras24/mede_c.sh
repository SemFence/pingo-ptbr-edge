# mede_c.sh NAME: builds c/, reads the 100 sentences as plain text in both voices and scores the WER
S=${S:?}; W=${W:?}; PY=~/Projects/fun/pivo-ptbr/.venv-mlx/bin/python; cd "$(dirname "$0")"; O=$S/out24/$1; cc -O2 -Wall -Wextra -o $S/falar24 c/falar.c c/pingo.c c/pingo_texto.c c/acoustic.c c/hn.c -lm || exit 1
for v in 0 1; do mkdir -p $O/$v; $S/falar24 -l $S/out24/frases100.txt $O/$v $v & done; wait
$PY -c "
import json,sys; r=json.load(open('$S/out24/v1/manifest.json')); n={'F_s4':0,'M_sm4':1}; k={'F_s4':0,'M_sm4':0}
for x in r: x['wav']='$O/%d/%03d.wav'%(n[x['voice']],k[x['voice']]); k[x['voice']]+=1
json.dump(r,open('$O/manifest.json','w'),ensure_ascii=False)"
$PY para16.py $O; (cd $S && $PY $W/score.py ${O}_16k 2>&1 | grep WER | sed 's/.*out24.//')
