import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))

import pytest
from regras import (
    carregar_mapa, mapa_de_linhas, validar_mapa, novo_estado, pedir_direcao, aplicar_pedidos, mover,
    processar_tick, houve_captura, Personagem, Estado, papeis_da_rodada,
    vencedor_da_rodada, vencedor_da_partida, estado_para_mensagem, Resultado,
)

MAPA_EXEMPLO = """\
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
"""


def mapa(*linhas):
    return mapa_de_linhas(list(linhas))


def roda(estado, m, ticks, **kw):
    for _ in range(ticks):
        estado = processar_tick(estado, m, **kw)
    return estado


# ---------------- mapa ----------------
def test_carrega_mapa_exemplo(tmp_path):
    arq = tmp_path / "mapa.txt"
    arq.write_text(MAPA_EXEMPLO)
    m = carregar_mapa(arq)
    assert (m.largura, m.altura) == (19, 11)
    assert m.inicio_pacman == (1, 1)
    assert m.inicio_fantasma == (17, 9)
    assert (1, 1) not in m.pastilhas and (17, 9) not in m.pastilhas
    assert (2, 1) in m.pastilhas
    assert validar_mapa(m) == []


def test_validar_mapa_acusa_problemas():
    m = mapa("#####", "#P.F ", "#####")          # contorno aberto à direita
    assert validar_mapa(m)


# ---------------- movimento ----------------
def test_parede_bloqueia_movimento():
    m = mapa("####", "#PF#", "####")
    p = Personagem(1, 1, dir="LEFT", movendo=True)
    p = mover(p, m)
    assert (p.x, p.y) == (1, 1)
    assert p.movendo is False


def test_anda_ate_bater_na_parede():
    m = mapa("#####", "#P.F#", "#####")
    p = pedir_direcao(Personagem(1, 1), "RIGHT")
    p = mover(p, m)
    assert (p.x, p.y) == (2, 1)
    p = mover(p, m)                     # continua sozinho, sem novo pedido
    assert (p.x, p.y) == (3, 1)
    p = mover(p, m)                     # parede: para
    assert (p.x, p.y) == (3, 1) and not p.movendo


def test_nao_anda_sem_pedido():
    m = mapa("#####", "#P.F#", "#####")
    p = mover(Personagem(1, 1), m)
    assert (p.x, p.y) == (1, 1)


def test_curva_antecipada():
    m = mapa("#####", "#P..#", "##.##", "##.F#", "#####")
    p = pedir_direcao(Personagem(1, 1), "RIGHT")
    p = mover(p, m)                              # (2,1)
    p = pedir_direcao(p, "DOWN")                 # (2,2) livre: vira no próximo passo
    p = mover(p, m)
    assert (p.x, p.y) == (2, 2) and p.dir == "DOWN"


def test_curva_antecipada_espera_ficar_livre():
    m = mapa("######", "#P...#", "#.##.#", "#F...#", "######")
    p = pedir_direcao(Personagem(1, 1), "RIGHT")
    p = mover(p, m)                              # (2,1)
    p = pedir_direcao(p, "DOWN")                 # (2,2) é parede: guarda
    assert p.prox == "DOWN"
    p = mover(p, m)                              # segue RIGHT -> (3,1)
    assert (p.x, p.y) == (3, 1) and p.dir == "RIGHT" and p.prox == "DOWN"
    p = mover(p, m)                              # (3,2) parede ainda -> (4,1)
    assert (p.x, p.y) == (4, 1)
    p = mover(p, m)                              # (4,2) livre -> vira sozinho
    assert (p.x, p.y) == (4, 2) and p.dir == "DOWN" and p.prox is None


def test_novo_pedido_substitui_o_guardado():
    p = pedir_direcao(Personagem(1, 1), "UP")
    p = pedir_direcao(p, "LEFT")
    assert p.prox == "LEFT"


def test_direcao_invalida_ignorada():
    p = pedir_direcao(Personagem(1, 1), "CIMA")
    assert p.prox is None

def test_aplicar_pedidos_registra_so_os_pedidos_validos():
    m = mapa_de_linhas(MAPA_EXEMPLO.splitlines())
    e = aplicar_pedidos(novo_estado(m), "DOWN", None)
    assert e.pacman.prox == "DOWN"
    assert e.fantasma.prox is None


# ---------------- captura ----------------
def test_captura_na_mesma_casa():
    m = mapa("#######", "#P.. F#", "#######")
    e = novo_estado(m)
    e = Estado(Personagem(2, 1, "RIGHT", None, True),
               Personagem(4, 1, "LEFT", None, True), frozenset({(3, 1)}), tick=3)
    e = processar_tick(e, m)                     # tick 4: os dois andam e chegam em (3,1)
    assert e.resultado == Resultado("capturado", "fantasma")


def test_captura_passando_um_pelo_outro():
    m = mapa("######", "#P  F#", "######")
    e = Estado(Personagem(2, 1, "RIGHT", None, True),
               Personagem(3, 1, "LEFT", None, True), frozenset({(1, 1)}), tick=3)
    e = processar_tick(e, m)                     # trocam de casa
    assert (e.pacman.x, e.fantasma.x) == (3, 2)
    assert e.resultado == Resultado("capturado", "fantasma")


def test_houve_captura_sem_contato():
    a = Personagem(1, 1)
    b = Personagem(5, 1)
    assert not houve_captura(a, b, Personagem(2, 1), Personagem(4, 1))


# ---------------- pastilhas ----------------
def test_pacman_come_pastilha_e_ela_some():
    m = mapa("#######", "#P..  #", "#    F#", "#######")
    e = novo_estado(m)
    e = Estado(e.pacman, e.fantasma, frozenset({(2, 1), (3, 1)}))
    e = Estado(pedir_direcao(e.pacman, "RIGHT"), e.fantasma, e.pastilhas)
    e = roda(e, m, 4)
    assert (e.pacman.x, e.pacman.y) == (2, 1)
    assert e.pastilhas == frozenset({(3, 1)})


def test_fantasma_pisa_na_pastilha_e_ela_continua():
    m = mapa("#######", "#P    #", "#.. F #", "#######")
    pastilhas = frozenset({(2, 2)})
    e = Estado(Personagem(1, 1), Personagem(3, 2, "LEFT", None, True), pastilhas)
    e = roda(e, m, 4)
    assert (e.fantasma.x, e.fantasma.y) == (2, 2)
    assert e.pastilhas == pastilhas


# ---------------- fim de rodada ----------------
def test_rodada_termina_na_ultima_pastilha():
    m = mapa("#####", "#P.F#", "#####")
    e = Estado(pedir_direcao(Personagem(1, 1), "RIGHT"),
               Personagem(3, 1), frozenset({(2, 1)}))
    e = roda(e, m, 4)
    assert e.resultado == Resultado("pastilhas", "pacman")
    assert e.pastilhas == frozenset()


def test_fim_por_tempo_empata():
    m = mapa("#######", "#P.. F#", "#######")
    e = novo_estado(m)
    e = roda(e, m, 20 * 90 - 1, limite_ticks=20 * 90)
    assert e.resultado is None
    e = processar_tick(e, m, limite_ticks=20 * 90)
    assert e.resultado == Resultado("tempo", None)
    assert vencedor_da_rodada(papeis_da_rodada(1), e.resultado) == "empate"


def test_estado_final_nao_muda():
    m = mapa("#####", "#P.F#", "#####")
    e = Estado(Personagem(1, 1), Personagem(3, 1), frozenset({(2, 1)}), 5,
               Resultado("tempo", None))
    assert processar_tick(e, m) is e


def test_personagens_andam_so_a_cada_4_ticks():
    m = mapa("#########", "#P.....F#", "#########")
    e = Estado(pedir_direcao(Personagem(1, 1), "RIGHT"), Personagem(7, 1),
               frozenset({(6, 1)}))
    e = roda(e, m, 3)
    assert e.pacman.x == 1
    e = roda(e, m, 1)
    assert e.pacman.x == 2


def test_passo_diferente_para_o_fantasma():
    m = mapa("###########", "#P.......F#", "###########")
    e = Estado(Personagem(1, 1), pedir_direcao(Personagem(9, 1, "LEFT"), "LEFT"),
               frozenset({(5, 1)}))
    e = roda(e, m, 3, passo_fantasma=3)
    assert e.fantasma.x == 8


# ---------------- papéis e partida ----------------
def test_troca_de_papeis():
    assert papeis_da_rodada(1) == {"pacman": "J1", "fantasma": "J2"}
    assert papeis_da_rodada(2) == {"pacman": "J2", "fantasma": "J1"}
    cap = Resultado("capturado", "fantasma")
    assert vencedor_da_rodada(papeis_da_rodada(1), cap) == "J2"
    assert vencedor_da_rodada(papeis_da_rodada(2), cap) == "J1"


@pytest.mark.parametrize("rodadas, vencedor, vitorias", [
    (["J1", "J1"], "J1", {"J1": 2, "J2": 0}),
    (["J2", "J2"], "J2", {"J1": 0, "J2": 2}),
    (["J1", "J2"], "empate", {"J1": 1, "J2": 1}),
    (["empate", "empate"], "empate", {"J1": 0, "J2": 0}),
    (["J1", "empate"], "J1", {"J1": 1, "J2": 0}),
])
def test_vencedor_da_partida(rodadas, vencedor, vitorias):
    assert vencedor_da_partida(rodadas) == (vencedor, vitorias)


def test_mensagem_estado_segue_o_protocolo():
    m = mapa("#####", "#P.F#", "#####")
    e = novo_estado(m)
    msg = estado_para_mensagem(e, 90, 20)
    assert msg["tipo"] == "estado" and msg["tempo"] == 90.0
    assert msg["pacman"] == {"x": 1, "y": 1, "dir": "RIGHT"}
    assert msg["pastilhas"] == [[2, 1]]
