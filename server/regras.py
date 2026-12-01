"""Lógica pura do jogo (sem rede, sem threads, sem pygame).

Tudo aqui recebe um estado e devolve um NOVO estado: nada é alterado no lugar.
Assim o servidor (Pessoa 1) só chama estas funções e os testes (test_regras.py)
rodam sem precisar de sockets.

Coordenadas: x = coluna, y = linha, (0, 0) no canto superior esquerdo.
"""
from dataclasses import dataclass, replace
from typing import Optional

DIRECOES = {
    "UP": (0, -1),
    "DOWN": (0, 1),
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
}


# ----------------------------------------------------------------------
# Mapa
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class Mapa:
    linhas: tuple            # linhas originais (é isto que vai no "bemvindo")
    largura: int
    altura: int
    paredes: frozenset       # {(x, y), ...}
    pastilhas: frozenset     # pastilhas iniciais {(x, y), ...}
    inicio_pacman: tuple     # (x, y)
    inicio_fantasma: tuple   # (x, y)

    def livre(self, x, y):
        """True se (x, y) está dentro do mapa e não é parede."""
        return 0 <= x < self.largura and 0 <= y < self.altura and (x, y) not in self.paredes


def mapa_de_linhas(linhas):
    """Cria um Mapa a partir de uma lista de strings (uma por linha da grade)."""
    linhas = [l.rstrip("\r\n") for l in linhas]
    while linhas and not linhas[-1].strip():      # ignora linhas vazias no fim
        linhas.pop()
    if not linhas:
        raise ValueError("mapa vazio")
    largura = max(len(l) for l in linhas)
    linhas = [l.ljust(largura, "#") for l in linhas]  # linha curta: completa com parede

    paredes, pastilhas = set(), set()
    pac = fan = None
    for y, linha in enumerate(linhas):
        for x, c in enumerate(linha):
            if c == "#":
                paredes.add((x, y))
            elif c == ".":
                pastilhas.add((x, y))
            elif c == "P":
                pac = (x, y)
            elif c == "F":
                fan = (x, y)
            elif c != " ":
                raise ValueError(f"símbolo inválido {c!r} em ({x}, {y})")
    if pac is None or fan is None:
        raise ValueError("o mapa precisa ter um P e um F")
    return Mapa(tuple(linhas), largura, len(linhas), frozenset(paredes),
                frozenset(pastilhas), pac, fan)


def carregar_mapa(caminho):
    """Lê o mapa.txt e devolve um Mapa."""
    with open(caminho, encoding="utf-8") as f:
        return mapa_de_linhas(f.read().splitlines())


def validar_mapa(mapa):
    """Devolve uma lista de problemas encontrados (vazia = mapa ok).
    Útil para a Pessoa 4 conferir o mapa definitivo."""
    problemas = []
    for x in range(mapa.largura):
        for y in (0, mapa.altura - 1):
            if (x, y) not in mapa.paredes:
                problemas.append(f"contorno sem parede em ({x}, {y})")
    for y in range(mapa.altura):
        for x in (0, mapa.largura - 1):
            if (x, y) not in mapa.paredes:
                problemas.append(f"contorno sem parede em ({x}, {y})")
    # alcançabilidade (busca em largura a partir do P)
    vistos, fila = {mapa.inicio_pacman}, [mapa.inicio_pacman]
    while fila:
        x, y = fila.pop()
        for dx, dy in DIRECOES.values():
            v = (x + dx, y + dy)
            if v not in vistos and mapa.livre(*v):
                vistos.add(v)
                fila.append(v)
    for y in range(mapa.altura):
        for x in range(mapa.largura):
            if mapa.livre(x, y) and (x, y) not in vistos:
                problemas.append(f"casa inalcançável em ({x}, {y})")
    return problemas


# ----------------------------------------------------------------------
# Personagens e estado da rodada
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class Personagem:
    x: int
    y: int
    dir: str = "RIGHT"          # direção atual (também usada para desenhar)
    prox: Optional[str] = None  # "próxima direção" guardada (curva antecipada)
    movendo: bool = False       # só anda depois do primeiro pedido válido


@dataclass(frozen=True)
class Resultado:
    motivo: str                 # "capturado" | "pastilhas" | "tempo"
    vencedor: Optional[str]     # "pacman" | "fantasma" | None (empate)


@dataclass(frozen=True)
class Estado:
    pacman: Personagem
    fantasma: Personagem
    pastilhas: frozenset
    tick: int = 0
    resultado: Optional[Resultado] = None   # None enquanto a rodada está rolando


def novo_estado(mapa):
    """Estado do início de uma rodada: mapa reiniciado, todos nos pontos de início."""
    return Estado(
        pacman=Personagem(*mapa.inicio_pacman, dir="RIGHT"),
        fantasma=Personagem(*mapa.inicio_fantasma, dir="LEFT"),
        pastilhas=mapa.pastilhas,
    )


# ----------------------------------------------------------------------
# Movimento
# ----------------------------------------------------------------------
def pedir_direcao(p, direcao):
    """Registra o pedido do jogador como 'próxima direção'.
    Apertar outra direção substitui o pedido guardado."""
    if direcao not in DIRECOES:
        return p
    return replace(p, prox=direcao)


def aplicar_pedidos(estado, dir_pacman, dir_fantasma):
    """registra o pedido de direção de cada personagem (None=nenhum pedido)
    e devolve o novo estado"""
    return replace(estado,
                   pacman=pedir_direcao(estado.pacman, dir_pacman),
                   fantasma=pedir_direcao(estado.fantasma, dir_fantasma))


def mover(p, mapa):
    """Um passo de um personagem (chamar só nos ticks em que ele anda).

    1. Se há 'próxima direção' e ela está livre, vira nela.
    2. Anda uma casa na direção atual; se for parede, para (e continua
       tentando a 'próxima direção' nos passos seguintes).
    """
    if p.prox is not None:
        dx, dy = DIRECOES[p.prox]
        if mapa.livre(p.x + dx, p.y + dy):
            p = replace(p, dir=p.prox, prox=None, movendo=True)
    if not p.movendo:
        return p
    dx, dy = DIRECOES[p.dir]
    nx, ny = p.x + dx, p.y + dy
    if mapa.livre(nx, ny):
        return replace(p, x=nx, y=ny)
    return replace(p, movendo=False)   # bateu na parede


# ----------------------------------------------------------------------
# Captura
# ----------------------------------------------------------------------
def houve_captura(pac_antes, fan_antes, pac_depois, fan_depois):
    """Captura = mesma casa depois do tick, OU trocaram de casa entre si."""
    pos = lambda p: (p.x, p.y)
    if pos(pac_depois) == pos(fan_depois):
        return True
    return pos(pac_depois) == pos(fan_antes) and pos(fan_depois) == pos(pac_antes)


# ----------------------------------------------------------------------
# Um tick completo
# ----------------------------------------------------------------------
def processar_tick(estado, mapa, passo_pacman=4, passo_fantasma=4, limite_ticks=None):
    """Avança a rodada em 1 tick e devolve o novo Estado.

    Os dois movimentos são calculados ao mesmo tempo (a partir do estado antigo)
    e só depois a captura é verificada. Ordem das regras: captura -> pastilha
    -> tempo. `limite_ticks` = duração da rodada x ticks por segundo.
    Se estado.resultado já existe, devolve o estado sem mudar nada.
    """
    if estado.resultado is not None:
        return estado

    tick = estado.tick + 1
    pac = mover(estado.pacman, mapa) if tick % passo_pacman == 0 else estado.pacman
    fan = mover(estado.fantasma, mapa) if tick % passo_fantasma == 0 else estado.fantasma

    pastilhas = estado.pastilhas
    resultado = None
    if houve_captura(estado.pacman, estado.fantasma, pac, fan):
        resultado = Resultado("capturado", "fantasma")
    else:
        if (pac.x, pac.y) in pastilhas:        # só o Pac-Man come
            pastilhas = pastilhas - {(pac.x, pac.y)}
            if not pastilhas:
                resultado = Resultado("pastilhas", "pacman")
    if resultado is None and limite_ticks is not None and tick >= limite_ticks:
        resultado = Resultado("tempo", None)

    return Estado(pac, fan, pastilhas, tick, resultado)


def tempo_restante(estado, duracao_s, ticks_por_s):
    """Segundos que faltam (para o campo 'tempo' da mensagem estado)."""
    return max(0.0, duracao_s - estado.tick / ticks_por_s)


def estado_para_mensagem(estado, duracao_s, ticks_por_s):
    """Monta o dicionário da mensagem 'estado' do protocolo (seção 5)."""
    return {
        "tipo": "estado",
        "tempo": round(tempo_restante(estado, duracao_s, ticks_por_s), 1),
        "pacman": {"x": estado.pacman.x, "y": estado.pacman.y, "dir": estado.pacman.dir},
        "fantasma": {"x": estado.fantasma.x, "y": estado.fantasma.y, "dir": estado.fantasma.dir},
        "pastilhas": [list(p) for p in sorted(estado.pastilhas)],
    }


# ----------------------------------------------------------------------
# Rodadas e partida
# ----------------------------------------------------------------------
def papeis_da_rodada(numero):
    """Rodada 1: J1 é Pac-Man. Rodada 2: trocam."""
    if numero == 1:
        return {"pacman": "J1", "fantasma": "J2"}
    if numero == 2:
        return {"pacman": "J2", "fantasma": "J1"}
    raise ValueError("a partida só tem as rodadas 1 e 2")


def vencedor_da_rodada(papeis, resultado):
    """Converte 'pacman'/'fantasma'/None em 'J1'/'J2'/'empate' (campo vencedor_rodada)."""
    if resultado.vencedor is None:
        return "empate"
    return papeis[resultado.vencedor]


def vencedor_da_partida(vencedores_rodadas):
    """Recebe a lista de 'vencedor_rodada' (ex.: ['J1', 'empate']).
    Devolve (vencedor, vitorias) como no campo 'fim' do protocolo."""
    vitorias = {"J1": 0, "J2": 0}
    for v in vencedores_rodadas:
        if v in vitorias:
            vitorias[v] += 1
    if vitorias["J1"] > vitorias["J2"]:
        vencedor = "J1"
    elif vitorias["J2"] > vitorias["J1"]:
        vencedor = "J2"
    else:
        vencedor = "empate"
    return vencedor, vitorias
