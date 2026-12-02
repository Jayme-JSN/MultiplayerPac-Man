🇧🇷 Português · 🇺🇸 [English summary](#english-summary)

# Pac-Man Pega-Pega em Rede

Projeto final da disciplina **ECOS12A – Laboratório de Sistemas Distribuídos** (UNIFEI), sob orientação do
Prof. **Bruno Tardiole Kuehne**. Jogo de pega-pega para 2 jogadores, cada um em um computador: um é o Pac-Man, que tenta comer
todas as pastilhas do mapa, e o outro é o Fantasma, que tenta pegá-lo. Aplica conceitos de sistemas distribuídos, como
comunicação por sockets TCP, servidor autoritativo, concorrência com threads e protocolo de mensagens.


## Estrutura

```
MultiplayerPac-Man/
├── server/
│   ├── server.py          # conexões, threads, loop de ticks, rodadas e partida
│   ├── regras.py          # regras do jogo em funções puras, sem rede
│   └── mapaExemplo.txt    # mapa 19 x 11
├── cliente/
│   ├── cliente.py         # conexão, thread de escuta e loop do pygame
│   └── telas.py           # telas: inicial, espera, contagem, jogo, fim de rodada e final
├── testes/
│   ├── test_regras.py     # testes automáticos das regras
│   ├── simulacao.py       # simulação offline para balancear o jogo
│   ├── clienteTeste.py    # cliente de texto para testar o servidor
│   └── medirEstados.py    # mede quantos estados por segundo o servidor envia
├── docs/
│   └── demonstracao.png      # captura de tela do jogo
├── requirements.txt
└── README.md
```

## O jogo

Cada partida tem **2 rodadas**, com os papéis trocados entre elas. Vence a partida quem ganhar mais rodadas, e 1 a 1 é empate.

| Papel | Objetivo | Vence a rodada quando |
|---|---|---|
| Pac-Man | Comer todas as pastilhas | Come a última pastilha antes de acabar o tempo |
| Fantasma | Pegar o Pac-Man | Fica na mesma casa que ele, ou troca de casa com ele no mesmo tick |

Se os 90 segundos acabarem sem captura e sem o mapa limpo, a rodada termina empatada. Cada rodada começa com uma contagem de 3 segundos.

**Controles:** setas do teclado. Se o caminho da direção pedida estiver bloqueado, o pedido fica guardado e o personagem vira assim que a casa ficar livre (curva antecipada).

## Como funciona

O **servidor é o juiz**: guarda a posição oficial dos personagens e aplica todas as regras. Os clientes só enviam as teclas apertadas e desenham o que o servidor manda. Nenhum cliente decide se houve captura ou quem venceu.

- **Transporte:** TCP, porta 5000.
- **Formato:** cada mensagem é um objeto JSON em uma linha, terminado por `\n`, com o campo `tipo`.
- **Loop do jogo:** 20 ticks por segundo. A cada tick o servidor lê as teclas pedidas, aplica as regras e envia o estado aos dois clientes.

### Máquinas, threads e comunicação

O diagrama mostra o caminho de uma tecla pelas threads do servidor, uma partida de 20 ticks por segundo, e o que acontece quando um jogador sai. O Jogador 2 faz o mesmo que o Jogador 1, com a sua própria thread no servidor.

```mermaid
sequenceDiagram
    participant J1 as Jogador 1 (cliente)
    participant T1 as Thread do jogador (servidor)
    participant D as jogadores + lock
    participant G as Thread do jogo
    participant R as regras.py
    participant J2 as Jogador 2 (cliente)
    Note over J1,T1: a thread principal (aceitar) cria a thread do jogador e envia bemvindo
    J1->>T1: nome
    T1->>D: grava o nome (lock)
    Note over D,G: com 2 jogadores nomeados, a thread do jogo começa a rodada
    G-->>J1: rodada
    G-->>J2: rodada
    loop 20 vezes por segundo
        J1->>T1: mover (seta apertada)
        T1->>D: valida e grava dir (lock)
        G->>D: consumirDirecoes (lock)
        D-->>G: direções pedidas
        G->>R: aplicar_pedidos e processar_tick
        R-->>G: novo estado
        G-->>J1: estado
        G-->>J2: estado
    end
    G-->>J1: fim_rodada e fim
    G-->>J2: fim_rodada e fim
    alt o Jogador 1 sai no meio da rodada
        T1->>D: remove o jogador (lock)
        G->>D: percebe que sobrou menos de 2 jogadores
        G-->>J2: fim_rodada (desconexao) e fim
    end
```

As threads do servidor só se comunicam pelo dicionário `jogadores`, sempre com o lock, e o envio pela rede é feito fora dele. As regras ficam em funções puras, que a thread do jogo chama.

Uma terceira conexão recebe `cheio` e é recusada. Se um jogador sai no meio, o servidor manda `fim_rodada` com motivo `desconexao` e depois `fim`, com quem ficou como vencedor. Os motivos de fim de rodada são `capturado`, `pastilhas`, `tempo` e `desconexao`.

## Conceitos de sistemas distribuídos aplicados

- **Cliente-servidor com servidor autoritativo:** um único programa decide o estado do jogo, então não há conflito entre dois clientes e o jogo não depende dos relógios das máquinas.
- **Sockets TCP e protocolo próprio:** mensagens JSON, uma por linha, que funcionam como contrato entre servidor e cliente.
- **Cliente com rede e tela separadas:** o cliente escuta o servidor em uma thread própria e guarda as mensagens com um lock, e o loop do pygame (60 quadros por segundo) só consome o que chegou. Assim a janela não trava esperando a rede.
- **Concorrência no servidor:** uma thread de leitura por jogador, uma thread para o jogo e uma para aceitar conexões, com `threading.Lock` protegendo os dados compartilhados. O envio pela rede é feito fora do lock.
- **Loop de tempo fixo:** o servidor agenda cada tick pelo relógio monotônico, então o ritmo médio de 20 ticks por segundo se mantém mesmo quando um tick demora mais.
- **Regras isoladas da rede:** `regras.py` tem só funções puras, com estado imutável, que são testadas sem abrir servidor nem cliente. Os testes automáticos e a simulação com bots ajudam a achar erros e a balancear o jogo antes de jogar em rede.
- **Tratamento de falhas:** se um jogador sai, o servidor avisa o outro, declara-o vencedor e volta a esperar novos jogadores, sem reiniciar. Mensagens inválidas são ignoradas.
- **Controle de versão:** commits no padrão Conventional Commits e pull requests.

## Como executar

Requisitos: Python 3.11 ou mais novo. Só o cliente precisa do `pygame`.

```bash
git clone https://github.com/melfioree/MultiplayerPac-Man.git
cd MultiplayerPac-Man
py -m pip install -r requirements.txt
```

No Windows, use `py` no lugar de `python`. O `requirements.txt` instala o `pygame-ce` automaticamente quando o Python é o 3.14.

1. Em um computador, inicie o servidor:
```bash
py server/server.py
```
2. Em cada jogador, inicie o cliente:
```bash
py cliente/cliente.py
```
3. Na tela inicial, digite o **IP do servidor** (`127.0.0.1` se o servidor estiver no mesmo computador) e o seu nome. O jogo começa quando os dois jogadores estiverem conectados.

**Jogar em computadores diferentes:** descubra o IP do servidor (`ipconfig` no Windows, `ip addr` no Linux), libere a porta 5000 no firewall e digite esse IP no cliente. Os computadores precisam estar na mesma rede.

**Encerrar o servidor:** Ctrl+C.

**Testes:**
```bash
pytest testes/test_regras.py
py testes/simulacao.py --jogos 20
```
A simulação coloca dois bots para jogar centenas de rodadas sem rede e mostra quem vence mais, e serve para ajustar as velocidades.

**Constantes do jogo** (no começo de `server/server.py`): ticks por segundo, ticks por passo de cada personagem, duração da rodada, contagem e pausa entre rodadas.

## Limitações

O servidor tem uma única sala, para 2 jogadores. Depois do fim da partida, os jogadores precisam fechar o cliente para o servidor aceitar uma partida nova. Não há reconexão no meio da partida, e a conexão é sem criptografia.

## Créditos

Disciplina **ECOS12A** — Laboratório de Sistemas Distribuídos, UNIFEI (2026.2), ministrada pelo
Prof. **Bruno Tardiole Kuehne**. <br>
Código sob licença MIT

## Autores

Mel Cabral Fiore Brito ([@melfioree](https://github.com/melfioree)) — servidor e rede <br>
Debora Maria Rosa Siqueira ([@Debora-Siqueira](https://github.com/Debora-Siqueira)) — cliente e telas <br>
Jayme José dos Santos Neto ([@Jayme-JSN](https://github.com/Jayme-JSN)) — regras, testes e balanceamento <br>
Felipe Fernandes de Castro ([@Venix-cmd](https://github.com/Venix-cmd)) — arte, mapa e bots

Todos em Engenharia de Computação, UNIFEI.

---

<a name="english-summary"></a>

## English summary

Final project for the Distributed Systems Lab course (UNIFEI). A networked two-player tag game: one player is the Pac-Man, who must eat all the pellets, and the other is the Ghost, who must catch them. Each match has two rounds with swapped roles, and the player with more round wins takes the match.

* One authoritative **server** and two **clients** talk over TCP (port 5000) using one JSON message per line. The server applies all the rules; clients only send key presses and draw the state they receive.
* The server runs a fixed 20 ticks per second loop with one thread per player and a lock on shared data, and keeps running after a player disconnects.
* The game rules are pure functions in `regras.py`, covered by automated tests and by an offline bot simulation used to balance the game.
* Python and pygame, with pixel art graphics.

To run: `py server/server.py` on one computer and `py cliente/cliente.py` on each player's computer.
