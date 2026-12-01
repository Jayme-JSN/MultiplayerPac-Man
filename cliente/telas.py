import time
import pygame

LARGURA, ALTURA = 960, 720
CELULA = 32
BARRA = 56

FUNDO = (10, 10, 30)
BRANCO = (240, 240, 240)
AMARELO = (255, 220, 0)
VERMELHO = (230, 60, 60)
AZUL = (40, 60, 200)
CINZA = (120, 120, 140)
VERDE = (80, 220, 120)


def criar_fontes():
    # Para o visual pixel art, troque None por "assets/PressStart2P.ttf"
    return {
        "g": pygame.font.Font(None, 72),
        "m": pygame.font.Font(None, 40),
        "p": pygame.font.Font(None, 28),
    }


def texto(tela, fonte, s, cor=BRANCO, centro=None, topleft=None):
    img = fonte.render(s, True, cor)
    rect = img.get_rect()
    if centro:
        rect.center = centro
    elif topleft:
        rect.topleft = topleft
    tela.blit(img, rect)
    return rect


def nome_papel(papeis, meu_id):
    return "PAC-MAN" if papeis and papeis.get("pacman") == meu_id else "FANTASMA"


def estado_inicial(mapa):
    """Estado de exemplo para mostrar o mapa na contagem (antes do 1º 'estado')."""
    pac = fan = (1, 1)
    pastilhas = []
    for y, linha in enumerate(mapa):
        for x, c in enumerate(linha):
            if c == "P":
                pac = (x, y)
            elif c == "F":
                fan = (x, y)
            elif c == ".":
                pastilhas.append([x, y])
    return {
        "tempo": 90.0,
        "pacman": {"x": pac[0], "y": pac[1], "dir": "RIGHT"},
        "fantasma": {"x": fan[0], "y": fan[1], "dir": "LEFT"},
        "pastilhas": pastilhas,
    }


def estado_completo(ctx, estado):
    """Junta o 'estado' do servidor com dados que o cliente já conhece.
    (O protocolo não muda: são só chaves extras montadas localmente.)"""
    rod = ctx.get("rodada_msg") or {}
    e = dict(estado)
    e["mapa"] = ctx["mapa"]
    e["rodada"] = rod.get("rodada")
    e["papeis"] = rod.get("papeis")
    e["nomes"] = rod.get("nomes")
    return e


_fonte_jogo = None


def desenhar_jogo_provisorio(tela, estado, meu_id):
    """Quadrados coloridos até a Pessoa 4 entregar desenhar_jogo()."""
    global _fonte_jogo
    if _fonte_jogo is None:
        _fonte_jogo = pygame.font.Font(None, 26)
    fonte = _fonte_jogo
    mapa = estado["mapa"]
    linhas, colunas = len(mapa), max(len(l) for l in mapa)
    ox = (LARGURA - colunas * CELULA) // 2
    oy = BARRA + (ALTURA - BARRA - linhas * CELULA) // 2

    for y, linha in enumerate(mapa):
        for x, c in enumerate(linha):
            if c == "#":
                pygame.draw.rect(tela, AZUL, (ox + x * CELULA, oy + y * CELULA, CELULA, CELULA))
    for x, y in estado["pastilhas"]:
        pygame.draw.circle(tela, BRANCO, (ox + x * CELULA + CELULA // 2, oy + y * CELULA + CELULA // 2), 3)

    papeis = estado.get("papeis") or {}
    for chave, cor in (("pacman", AMARELO), ("fantasma", VERMELHO)):
        p = estado[chave]
        r = pygame.Rect(ox + p["x"] * CELULA + 3, oy + p["y"] * CELULA + 3, CELULA - 6, CELULA - 6)
        pygame.draw.rect(tela, cor, r, border_radius=8 if chave == "pacman" else 2)
        if papeis.get(chave) == meu_id:
            pygame.draw.rect(tela, BRANCO, r.inflate(6, 6), 2)
            texto(tela, fonte, "VOCÊ", BRANCO, centro=(r.centerx, r.top - 10))

    nomes = estado.get("nomes") or {}
    n_pac = nomes.get(papeis.get("pacman"), "?")
    n_fan = nomes.get(papeis.get("fantasma"), "?")
    linha1 = (f"Rodada {estado.get('rodada')}  |  Você: {nome_papel(papeis, meu_id)}  |  "
              f"Tempo: {int(estado['tempo'])}s  |  Pastilhas: {len(estado['pastilhas'])}")
    linha2 = f"Pac-Man: {n_pac}   Fantasma: {n_fan}"
    texto(tela, fonte, linha1, BRANCO, topleft=(12, 8))
    texto(tela, fonte, linha2, CINZA, topleft=(12, 32))


def _desenhar_mapa_com_estado(tela, ctx, estado):
    """Usa o desenhar_jogo da Pessoa 4 se existir; senão, o provisório."""
    completo = estado_completo(ctx, estado)
    try:
        from desenho import desenhar_jogo  # Pessoa 4
    except ImportError:
        desenhar_jogo = desenhar_jogo_provisorio
    desenhar_jogo(tela, completo, ctx["meu_id"])


def desenhar_inicial(tela, f, ctx):
    tela.fill(FUNDO)
    texto(tela, f["g"], "PAC-MAN PEGA-PEGA", AMARELO, centro=(LARGURA // 2, 130))
    for i, (rotulo, chave) in enumerate((("IP do servidor", "ip"), ("Seu nome", "nome"))):
        y = 270 + i * 120
        ativo = ctx["campo"] == chave
        texto(tela, f["p"], rotulo, CINZA, topleft=(LARGURA // 2 - 200, y - 34))
        caixa = pygame.Rect(LARGURA // 2 - 200, y, 400, 48)
        pygame.draw.rect(tela, BRANCO if ativo else CINZA, caixa, 3)
        cursor = "_" if ativo and int(time.time() * 2) % 2 == 0 else ""
        texto(tela, f["m"], ctx[chave] + cursor, BRANCO, topleft=(caixa.x + 12, caixa.y + 10))
    texto(tela, f["p"], "TAB troca de campo   ·   ENTER conecta", CINZA, centro=(LARGURA // 2, 540))
    if ctx.get("erro"):
        texto(tela, f["m"], ctx["erro"], VERMELHO, centro=(LARGURA // 2, 610))


def desenhar_espera(tela, f, ctx):
    tela.fill(FUNDO)
    texto(tela, f["m"], "Esperando o outro jogador...", BRANCO, centro=(LARGURA // 2, ALTURA // 2))
    if ctx.get("meu_id"):
        texto(tela, f["p"], f"Você é o {ctx['meu_id']}", CINZA, centro=(LARGURA // 2, ALTURA // 2 + 50))


def desenhar_contagem(tela, f, ctx):
    tela.fill(FUNDO)
    rod = ctx["rodada_msg"]
    _desenhar_mapa_com_estado(tela, ctx, estado_inicial(ctx["mapa"]))
    restante = rod.get("contagem", 3) - (time.time() - ctx["inicio_contagem"])
    numero = max(1, int(restante) + 1) if restante > 0 else 0
    faixa = pygame.Surface((LARGURA, 200), pygame.SRCALPHA)
    faixa.fill((0, 0, 0, 190))
    tela.blit(faixa, (0, ALTURA // 2 - 100))
    papel = nome_papel(rod.get("papeis"), ctx["meu_id"])
    texto(tela, f["m"], f"Rodada {rod.get('rodada')} – você é o {papel}", AMARELO,
          centro=(LARGURA // 2, ALTURA // 2 - 50))
    texto(tela, f["g"], str(numero) if numero else "JÁ!", BRANCO, centro=(LARGURA // 2, ALTURA // 2 + 30))


def desenhar_jogo(tela, f, ctx):
    tela.fill(FUNDO)
    if ctx.get("estado"):
        _desenhar_mapa_com_estado(tela, ctx, ctx["estado"])


def desenhar_fim_rodada(tela, f, ctx):
    desenhar_jogo(tela, f, ctx) 
    faixa = pygame.Surface((LARGURA, 160), pygame.SRCALPHA)
    faixa.fill((0, 0, 0, 200))
    tela.blit(faixa, (0, ALTURA // 2 - 80))
    msg = ctx["fim_rodada_msg"]
    motivo = msg.get("motivo")
    textos = {
        "capturado": "O Fantasma pegou o Pac-Man!",
        "pastilhas": "O Pac-Man comeu tudo!",
        "tempo": "Tempo esgotado: empate",
        "desconexao": "O outro jogador saiu",
    }
    texto(tela, f["m"], textos.get(motivo, "Fim da rodada"), AMARELO, centro=(LARGURA // 2, ALTURA // 2 - 20))
    v = msg.get("vencedor_rodada")
    if v == "empate":
        sub, cor = "Rodada empatada", CINZA
    elif v == ctx["meu_id"]:
        sub, cor = "Você ganhou a rodada!", VERDE
    else:
        sub, cor = "Você perdeu a rodada", VERMELHO
    texto(tela, f["m"], sub, cor, centro=(LARGURA // 2, ALTURA // 2 + 30))


def desenhar_final(tela, f, ctx):
    tela.fill(FUNDO)
    msg = ctx["fim_msg"]
    v = msg.get("vencedor")
    if v == "empate":
        titulo, cor = "EMPATE", CINZA
    elif v == ctx["meu_id"]:
        titulo, cor = "VOCÊ VENCEU!", VERDE
    else:
        titulo, cor = "VOCÊ PERDEU", VERMELHO
    texto(tela, f["g"], titulo, cor, centro=(LARGURA // 2, 200))
    vit = msg.get("vitorias", {})
    nomes = (ctx.get("rodada_msg") or {}).get("nomes", {})
    for i, jid in enumerate(("J1", "J2")):
        nome = nomes.get(jid, jid)
        marca = " (você)" if jid == ctx["meu_id"] else ""
        texto(tela, f["m"], f"{nome}{marca}: {vit.get(jid, 0)} rodada(s)", BRANCO,
              centro=(LARGURA // 2, 320 + i * 55))
    if ctx.get("pedi_revanche"):
        texto(tela, f["m"], "Aguardando o outro jogador...", CINZA, centro=(LARGURA // 2, 500))
    else:
        texto(tela, f["m"], "R para revanche", AMARELO, centro=(LARGURA // 2, 500))


def desenhar_erro(tela, f, ctx):
    tela.fill(FUNDO)
    texto(tela, f["g"], ctx.get("erro", "Erro"), VERMELHO, centro=(LARGURA // 2, ALTURA // 2 - 20))
    texto(tela, f["p"], "ENTER para voltar à tela inicial", CINZA, centro=(LARGURA // 2, ALTURA // 2 + 60))