@echo off
set PYTHONPATH=C:\Users\voce\AI\edge24k\chotu-tts\src;C:\Users\voce\AI\edge24k\chotu-tts
set CHOTU_PAD_ID=220
set PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
cd /d C:\Users\voce\AI\edge24k
set PY=C:\Users\voce\AI\envs\reverb\Scripts\python.exe
%PY% -u chotu-tts\training\train_vocoder.py --manifest data24\manifest_train.jsonl --out-dir runs\s3c --stage 3 --steps 8000 --max-minutes 100 --batch-size 6 --crop-frames 64 --lr-g 4e-5 --warmup-steps 200 --device cuda --amp bf16 --init-predictor runs\s2\checkpoints\v03_s2_step16000.pt --init-ckpt chotu_pretrained\chotu_tts_v0_3.pt --no-init-voice-table --save-every 1000 --log-every 100 --eval-every 1000 --val-fraction 0.02 > s3.log 2>&1
