"""Simulação offline com bots para testar e balancear a velocidade dos personagens.

Exemplos de uso:
    python testes/simulacao.py
    python testes/simulacao.py --mapa server/mapaExemplo.txt --jogos 300
    python testes/simulacao.py --passos-fantasma 4 3 --passo-pacman 4 --alerta 4
"""
import argparse
import os
import random
import sys
from collections import deque

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

from regras import (DIRECOES, carregar_mapa, mapa_de_linhas, novo_estado,
                    pedir_direcao, processar_tick, validar_mapa)

MAPA_PADRAO = """\
###################
#P.......#........#
#.##.###.#.###.##.#
#.................#
#.##.#.#####.#.##.#
#....#...#...#....#
####.###.#.###.####
#.................#
#.##.###.#.###.##.#
#........#.......F#
###################
""".splitlines()

TPS = 20
DURACAO = 90


def distancias(mapa, origem):
    """Calcula a menor distância (em passos) da origem até cada casa livre."""
    dist = {origem: 0}
    fila = deque([origem])
    while fila:
        x, y = fila.popleft()
        for dx, dy in DIRECOES.values():
            v = (x + dx, y + dy)
            if v not in dist and mapa.livre(*v):
                dist[v] = dist[(x, y)] + 1
                fila.append(v)
    return dist


def vizinhos(mapa, pos):
    return [(d, (pos[0] + dx, pos[1] + dy)) for d, (dx, dy) in DIRECOES.items()
            if mapa.livre(pos[0] + dx, pos[1] + dy)]


def decide_fantasma(estado, mapa):
    """Vai para o vizinho mais próximo do Pac-Man."""
    dist = distancias(mapa, (estado.pacman.x, estado.pacman.y))
    opcoes = vizinhos(mapa, (estado.fantasma.x, estado.fantasma.y))
    return min(opcoes, key=lambda o: dist.get(o[1], 10**6))[0]


def decide_pacman(estado, mapa, alerta, rng):
    """Foge se o Fantasma entrar no raio de alerta; caso contrário, busca a pastilha mais perto."""
    dist_fan = distancias(mapa, (estado.fantasma.x, estado.fantasma.y))
    opcoes = vizinhos(mapa, (estado.pacman.x, estado.pacman.y))
    rng.shuffle(opcoes)  # evita viés em caso de empate
    perigo = [o for o in opcoes if dist_fan.get(o[1], 99) <= alerta]
    if perigo:
        return max(opcoes, key=lambda o: dist_fan.get(o[1], 99))[0]
    melhor, melhor_d = opcoes[0][0], 10**6
    for d, casa in opcoes:
        dist = distancias(mapa, casa)
        alvo = min((dist[p] for p in estado.pastilhas if p in dist), default=10**6)
        if alvo < melhor_d:
            melhor, melhor_d = d, alvo
    return melhor


def joga_rodada(mapa, passo_pacman, passo_fantasma, alerta, rng):
    estado = novo_estado(mapa)
    limite = TPS * DURACAO
    while estado.resultado is None:
        # só recalcula a rota nos ticks em que o personagem realmente vai andar
        t = estado.tick + 1
        pac, fan = estado.pacman, estado.fantasma
        if t % passo_pacman == 0:
            pac = pedir_direcao(pac, decide_pacman(estado, mapa, alerta, rng))
        if t % passo_fantasma == 0:
            fan = pedir_direcao(fan, decide_fantasma(estado, mapa))
        estado = type(estado)(pac, fan, estado.pastilhas, estado.tick, None)
        estado = processar_tick(estado, mapa, passo_pacman, passo_fantasma, limite)
    return estado


def experimento(mapa, jogos, passo_pacman, passo_fantasma, alerta, semente):
    rng = random.Random(semente)
    contagem = {"capturado": 0, "pastilhas": 0, "tempo": 0}
    ticks_total = 0
    for _ in range(jogos):
        e = joga_rodada(mapa, passo_pacman, passo_fantasma, alerta, rng)
        contagem[e.resultado.motivo] += 1
        ticks_total += e.tick
    return contagem, ticks_total / jogos / TPS


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mapa", help="caminho do mapa .txt (padrão: mapa de exemplo)")
    ap.add_argument("--jogos", type=int, default=200, help="rodadas por configuração")
    ap.add_argument("--passo-pacman", type=int, default=4)
    ap.add_argument("--passos-fantasma", type=int, nargs="+", default=[4, 3])
    ap.add_argument("--alerta", type=int, default=4, help="distância em que o Pac-Man foge")
    ap.add_argument("--semente", type=int, default=1)
    a = ap.parse_args()

    mapa = carregar_mapa(a.mapa) if a.mapa else mapa_de_linhas(MAPA_PADRAO)
    problemas = validar_mapa(mapa)
    if problemas:
        print("AVISO: problemas no mapa:", *problemas[:5], sep="\n  ")
    print(f"Mapa {mapa.largura}x{mapa.altura}, {len(mapa.pastilhas)} pastilhas, "
          f"{a.jogos} rodadas por linha, Pac-Man passo {a.passo_pacman}\n")
    print(f"{'passo fantasma':>14} | {'Fantasma vence':>14} | {'Pac-Man vence':>13} | "
          f"{'empate (tempo)':>14} | {'duração média':>13}")
    for pf in a.passos_fantasma:
        c, dur = experimento(mapa, a.jogos, a.passo_pacman, pf, a.alerta, a.semente)
        n = a.jogos
        print(f"{pf:>14} | {100*c['capturado']/n:>13.1f}% | {100*c['pastilhas']/n:>12.1f}% | "
              f"{100*c['tempo']/n:>13.1f}% | {dur:>11.1f} s")


if __name__ == "__main__":
    main()
