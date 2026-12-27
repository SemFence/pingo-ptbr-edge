# Fazer um dicionário para o Pingo em inglês

Só precisa de Python 3. Escreva uma palavra por linha, seguida dos sons separados por espaço:

    o autor  G UW0 S T AA1 V OW0
    Obex     oʊ1 b ɛ k s
    NASA     n æ1 s ə

- **ARPAbet**, como no CMUdict: maiúsculas, com 0, 1 ou 2 na vogal. É o jeito mais fácil: a palavra costuma já estar em http://www.speech.cs.cmu.edu/cgi-bin/cmudict
- **Os sons do Pingo**, da tabela [SONS.md](../SONS.md): ponha 1 depois da vogal mais forte e 2 na segunda mais forte.

Depois:

    python3 faz_dicionario.py palavras.txt -o meu.dic
    python3 faz_dicionario.py --ver meu.dic gustavo obex

Linhas com erro são mostradas e ficam de fora; as outras são gravadas. Plural, "'s", "-ed" e "-ing" saem sozinhos da palavra gravada.

## Somar ou trocar

- **Somar (recomendado):** o seu arquivo é consultado antes do dicionário do Pingo. Bom para nomes, marcas e cidades.
- **Trocar:** use `--sozinho`, que deixa de fora o que as regras já leem certo. O CMUdict inteiro vira 414 KiB, mas só ele dá 6% de sons diferentes do anotado, contra 1,3% do nosso completo: ele não traz as formas fracas ("the", "a", "of") como a voz aprendeu.

## Usar

- **Placa:** `esp32/troca_dicionario.sh PORTA meu meu.dic`
- **C:** `en_abre(0, memoria, tamanho)` para somar, `en_abre(1, ...)` para trocar (`c/en_texto.h`)
- **Python:** `Pingo("./libpingo.so").dictionary("meu.dic", own=True)`

O arquivo guarda só a diferença entre a palavra e o que as regras de leitura diriam. Por isso vale para uma versão das regras: se elas mudarem, o programa recusa o arquivo e é só gerar de novo. Arquivo estragado também é recusado.

`../dicionarios/completo.dic` e `pequeno.dic` são os mesmos que vêm embutidos. `sons.json` traz a conversão do ARPAbet, aprendida com o CMUdict (BSD, Carnegie Mellon) e o tiny-voca (CC BY 4.0).
