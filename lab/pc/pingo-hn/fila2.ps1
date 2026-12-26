# Treina as duas etapas do vocoder hn em seguida.
Set-Location C:\Users\voce\jobs\pingo-hn
$py = "C:\Users\voce\AI\envs\cuda\Scripts\python.exe"
cmd /c "echo INICIO %DATE% %TIME% >> fila.log"
cmd /c "$py -u train.py --data train --val val --out e1 --steps 20000 --batch 32 --frames 80 --lr 2e-3 >> e1.log 2>&1"
cmd /c "$py -u train.py --data train --val val --out e2 --init e1\final.pt --steps 20000 --batch 32 --frames 80 --lr 5e-4 --gan 1 --pred 0.5 >> e2.log 2>&1"
cmd /c "echo ACABOU %DATE% %TIME% >> fila.log"
