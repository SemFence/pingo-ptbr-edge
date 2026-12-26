@echo off
set PYTHONPATH=C:\Users\voce\AI\edge24k\chotu-tts\src;C:\Users\voce\AI\edge24k\chotu-tts
set CHOTU_PAD_ID=220
cd /d C:\Users\voce\AI\edge24k
set PY=C:\Users\voce\AI\envs\reverb\Scripts\python.exe
%PY% -u chotu-tts\training\train.py --manifest data24\manifest_train.jsonl --out-dir runs\s1 --stage 1 --steps 4000 --batch-size 32 --lr 5e-4 --warmup-steps 200 --device cuda --model-cfg model_cfg.json --save-every 1000 --val-every 1000 --log-every 100 --val-fraction 0.02 > s1.log 2>&1
%PY% -u chotu-tts\training\train.py --manifest data24\manifest_train.jsonl --out-dir runs\s2 --stage 2 --steps 24000 --batch-size 32 --crop-frames 160 --lr 5e-4 --warmup-steps 300 --device cuda --model-cfg model_cfg.json --resume runs\s1\checkpoints\v03_s1_latest.pt --save-every 4000 --val-every 2000 --log-every 200 --val-fraction 0.02 > s2.log 2>&1
