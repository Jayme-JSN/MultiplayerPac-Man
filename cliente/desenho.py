import os
import pygame

TAM_SPRITE = 16                    # tamanho da imagem original (16x16)
ESCALA = 2                         # ampliacao na tela (2x -> 32x32)
CASA = TAM_SPRITE * ESCALA         # tamanho de cada casa na tela

PASTA_ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

ARQUIVOS = ("pacman.png", "fantasma.png", "parede.png", "chao.png", "pastilha.png")

DIRECOES = ("RIGHT", "LEFT", "UP", "DOWN")

COR_FUNDO = (10, 10, 24)
COR_PACMAN = (255, 221, 0)
COR_FANTASMA = (255, 90, 130)

# Cache: imagens e fontes sao carregadas uma unica vez
_cache = {}


def arquivos_faltando():
    """Nomes dos PNGs obrigatorios que nao estao em cliente/assets/ (lista vazia = tudo ok)."""
    return [n for n in ARQUIVOS if not os.path.exists(os.path.join(PASTA_ASSETS, n))]


def _png(nome):
    return pygame.image.load(os.path.join(PASTA_ASSETS, nome)).convert_alpha()


def _ampliar(img):
    # scale (e nao smoothscale) mantem o pixel "quadradinho"
    return pygame.transform.scale(img, (CASA, CASA))


def _girar(img, direcao):
    """`img` olha para a direita; devolve a versao virada para `direcao`.
    Roda so ao carregar (uma vez por direcao), nao a cada quadro."""
    if direcao == "LEFT":
        return pygame.transform.flip(img, True, False)   
    if direcao == "UP":
        return pygame.transform.rotate(img, 90)
    if direcao == "DOWN":
        return pygame.transform.rotate(img, -90)
    return img


def _carregar_assets():
    if "assets" in _cache:
        return _cache["assets"]

    faltando = arquivos_faltando()
    if faltando:
        raise FileNotFoundError(
            f"Faltam imagens em {PASTA_ASSETS}: {', '.join(faltando)}. "
            "Coloque os PNGs nessa pasta (ou crie os que faltam com: py cliente/gerar_assets.py)."
        )

    pacman = _ampliar(_png("pacman.png"))
    a = {"pacman": {d: _girar(pacman, d) for d in DIRECOES}}

    a["fantasma"] = _ampliar(_png("fantasma.png"))
    a["parede"] = _ampliar(_png("parede.png"))
    a["chao"] = _ampliar(_png("chao.png"))
    a["pastilha"] = _ampliar(_png("pastilha.png"))

    _cache["assets"] = a
    return a


def _fonte(tamanho):
    chave = ("fonte", tamanho)
    if chave not in _cache:
        caminho = os.path.join(PASTA_ASSETS, "PressStart2P.ttf")
        if os.path.exists(caminho):
            _cache[chave] = pygame.font.Font(caminho, tamanho)
        else:
            _cache[chave] = pygame.font.SysFont("consolas,couriernew,monospace", tamanho + 4, bold=True)
    return _cache[chave]



def _dimensoes(mapa):
    return max(len(l) for l in mapa), len(mapa)


def tamanho_tela(mapa):
    """Tamanho da janela para esse mapa: use em pygame.display.set_mode()."""
    colunas, linhas = _dimensoes(mapa)
    return colunas * CASA, linhas * CASA


def _superficie_mapa(mapa):
    """Parede e chao nao mudam durante a rodada: desenha uma vez e reaproveita."""
    chave = tuple(mapa)
    if _cache.get("mapa_chave") != chave:
        a = _carregar_assets()
        colunas, linhas = _dimensoes(mapa)
        surf = pygame.Surface((colunas * CASA, linhas * CASA))
        for y, linha in enumerate(mapa):
            for x in range(colunas):
                c = linha[x] if x < len(linha) else "#"
                surf.blit(a["parede"] if c == "#" else a["chao"], (x * CASA, y * CASA))
        _cache["mapa_chave"] = chave
        _cache["mapa_surf"] = surf
    return _cache["mapa_surf"]



def _desenhar_marca_voce(tela, dados, cor, ox, oy):
    """'VOCE' + setinha em cima do proprio personagem."""
    cx = ox + dados["x"] * CASA + CASA // 2
    topo = oy + dados["y"] * CASA
    seta = [(cx - 4, topo - 5), (cx + 4, topo - 5), (cx, topo - 1)]
    pygame.draw.polygon(tela, (0, 0, 0), [(px + 1, py + 1) for px, py in seta])  # sombra
    pygame.draw.polygon(tela, cor, seta)
    fonte = _fonte(8)
    for deslocamento, cor_texto in ((1, (0, 0, 0)), (0, cor)):                   # sombra, texto
        img = fonte.render("VOCÊ", False, cor_texto)
        tela.blit(img, img.get_rect(midbottom=(cx + deslocamento, topo - 7 + deslocamento)))


def desenhar_jogo(tela, estado, meu_id):
    """Desenha um quadro: mapa, pastilhas, personagens e a marca 'VOCE'."""
    a = _carregar_assets()
    mapa = estado["mapa"]
    colunas, linhas = _dimensoes(mapa)

    tela.fill(COR_FUNDO)
    
    ox = max(0, (tela.get_width() - colunas * CASA) // 2)
    oy = max(0, (tela.get_height() - linhas * CASA) // 2)

    
    tela.blit(_superficie_mapa(mapa), (ox, oy))

    
    for x, y in estado.get("pastilhas", []):
        tela.blit(a["pastilha"], (ox + x * CASA, oy + y * CASA))

    
    pac, fan = estado["pacman"], estado["fantasma"]
    direcao = pac.get("dir", "RIGHT")
    if direcao not in DIRECOES:
        direcao = "RIGHT"
    tela.blit(a["pacman"][direcao], (ox + pac["x"] * CASA, oy + pac["y"] * CASA))
    tela.blit(a["fantasma"], (ox + fan["x"] * CASA, oy + fan["y"] * CASA))


    papeis = estado.get("papeis") or {}      
    if papeis.get("pacman") == meu_id:
        _desenhar_marca_voce(tela, pac, COR_PACMAN, ox, oy)
    else:
        _desenhar_marca_voce(tela, fan, COR_FANTASMA, ox, oy)
