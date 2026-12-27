# Pingo em inglês, motor de computador
Texto em inglês -> fala em 24 kHz, 1 thread, sem arquivos nem bibliotecas.

    make TAM=e48            # 131 mil parâmetros; TAM=e96: 435 mil
    ./falar_e48 "It's 3:45 p.m. and 25% colder." saida.wav 0     # 0 feminina, 1 masculina
    ./mede_e48 0 /tmp       # tempo nos 5 textos da lista
    make TAM=e48 libpingo_e48.so    # para Python: ver pingo.py

`en_texto.*` e `en_dados.h` vêm de `../c` (gerados por `../texto`); `vet.h` e `hn.*` são os de `../../letras24-leve/pc`.
Dados: tiny-voca (Muhammed Nazeem, CC BY 4.0) e misaki (hexgrad, Apache-2.0).
