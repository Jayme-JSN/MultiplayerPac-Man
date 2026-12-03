"""Lógica pura do jogo (sem rede, threads ou pygame).

As funções recebem um estado e retornam um novo estado sem alterar o anterior.
Coordenadas: x = coluna, y = linha, com (0, 0) no canto superior esquerdo.
"""
from dataclasses import dataclass, replace
from typing import Optional

DIRECOES = {
    "UP": (0, -1),
    "DOWN": (0, 1),
    "LEFT": (-1, 0),
    "RIGHT": (1, 0),
}


@dataclass(frozen=True)
class Mapa:
    linhas: tuple            # linhas originais enviadas no "bemvindo"
    largura: int
    altura: int
    paredes: frozenset       # {(x, y), ...}
    pastilhas: frozenset     # {(x, y), ...}
    inicio_pacman: tuple     # (x, y)
    inicio_fantasma: tuple   # (x, y)

    def livre(self, x, y):
        return 0 <= x < self.largura and 0 <= y < self.altura and (x, y) not in self.paredes


def mapa_de_linhas(linhas):
    """Monta um Mapa a partir das strings da grade."""
    linhas = [l.rstrip("\r\n") for l in linhas]
    while linhas and not linhas[-1].strip():
        linhas.pop()
    if not linhas:
        raise ValueError("mapa vazio")
    largura = max(len(l) for l in linhas)
    linhas = [l.ljust(largura, "#") for l in linhas]  # preenche linhas curtas com parede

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
    with open(caminho, encoding="utf-8") as f:
        return mapa_de_linhas(f.read().splitlines())


def validar_mapa(mapa):
    """Retorna uma lista de problemas no mapa (vazia se estiver tudo certo)."""
    problemas = []
    for x in range(mapa.largura):
        for y in (0, mapa.altura - 1):
            if (x, y) not in mapa.paredes:
                problemas.append(f"contorno sem parede em ({x}, {y})")
    for y in range(mapa.altura):
        for x in (0, mapa.largura - 1):
            if (x, y) not in mapa.paredes:
                problemas.append(f"contorno sem parede em ({x}, {y})")

    # confere se todas as casas livres são alcançáveis a partir do Pac-Man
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


@dataclass(frozen=True)
class Personagem:
    x: int
    y: int
    dir: str = "RIGHT"
    prox: Optional[str] = None  # direção guardada para virar assim que abrir espaço
    movendo: bool = False       # fica parado até o primeiro comando válido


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
    resultado: Optional[Resultado] = None


def novo_estado(mapa):
    return Estado(
        pacman=Personagem(*mapa.inicio_pacman, dir="RIGHT"),
        fantasma=Personagem(*mapa.inicio_fantasma, dir="LEFT"),
        pastilhas=mapa.pastilhas,
    )


def pedir_direcao(p, direcao):
    """Guarda a próxima direção desejada (sobrescreve o pedido anterior)."""
    if direcao not in DIRECOES:
        return p
    return replace(p, prox=direcao)


def aplicar_pedidos(estado, dir_pacman, dir_fantasma):
    return replace(estado,
                   pacman=pedir_direcao(estado.pacman, dir_pacman),
                   fantasma=pedir_direcao(estado.fantasma, dir_fantasma))


def mover(p, mapa):
    """Executa um passo: vira na direção guardada se estiver livre e avança."""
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
    return replace(p, movendo=False)


def houve_captura(pac_antes, fan_antes, pac_depois, fan_depois):
    """Verdadeiro se terminaram na mesma casa ou cruzaram um pelo outro."""
    pos = lambda p: (p.x, p.y)
    if pos(pac_depois) == pos(fan_depois):
        return True
    return pos(pac_depois) == pos(fan_antes) and pos(fan_depois) == pos(pac_antes)


def processar_tick(estado, mapa, passo_pacman=4, passo_fantasma=4, limite_ticks=None):
    """Avança 1 tick. Prioridade de checagem: captura > pastilhas > tempo."""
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
        if (pac.x, pac.y) in pastilhas:
            pastilhas = pastilhas - {(pac.x, pac.y)}
            if not pastilhas:
                resultado = Resultado("pastilhas", "pacman")
    if resultado is None and limite_ticks is not None and tick >= limite_ticks:
        resultado = Resultado("tempo", None)

    return Estado(pac, fan, pastilhas, tick, resultado)


def tempo_restante(estado, duracao_s, ticks_por_s):
    return max(0.0, duracao_s - estado.tick / ticks_por_s)


def estado_para_mensagem(estado, duracao_s, ticks_por_s):
    return {
        "tipo": "estado",
        "tempo": round(tempo_restante(estado, duracao_s, ticks_por_s), 1),
        "pacman": {"x": estado.pacman.x, "y": estado.pacman.y, "dir": estado.pacman.dir},
        "fantasma": {"x": estado.fantasma.x, "y": estado.fantasma.y, "dir": estado.fantasma.dir},
        "pastilhas": [list(p) for p in sorted(estado.pastilhas)],
    }


def papeis_da_rodada(numero):
    if numero == 1:
        return {"pacman": "J1", "fantasma": "J2"}
    if numero == 2:
        return {"pacman": "J2", "fantasma": "J1"}
    raise ValueError("a partida só tem as rodadas 1 e 2")


def vencedor_da_rodada(papeis, resultado):
    if resultado.vencedor is None:
        return "empate"
    return papeis[resultado.vencedor]


def vencedor_da_partida(vencedores_rodadas):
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
