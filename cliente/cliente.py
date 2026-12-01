import json
import socket
import sys
import threading
import time
import pygame
import telas

PORTA = 5000

TECLAS = {
    pygame.K_UP: "UP",
    pygame.K_DOWN: "DOWN",
    pygame.K_LEFT: "LEFT",
    pygame.K_RIGHT: "RIGHT",
}

class Conexao:

    def __init__(self):
        self.sock = None
        self.lock = threading.Lock()
        self.ultimas = {}      
        self.eventos = []
        self.encerrada = False

    def conectar(self, ip, nome):
        self.sock = socket.create_connection((ip, PORTA), timeout=3)
        self.sock.settimeout(None)
        threading.Thread(target=self._ouvir, daemon=True).start()
        self.enviar({"tipo": "nome", "nome": nome})

    def _ouvir(self):
        try:
            arquivo = self.sock.makefile("r", encoding="utf-8")
            for linha in arquivo:
                try:
                    msg = json.loads(linha)
                except json.JSONDecodeError:
                    continue
                tipo = msg.get("tipo")
                with self.lock:
                    self.ultimas[tipo] = msg
                    if tipo == "rodada":
                        self.ultimas.pop("estado", None)  
                    if tipo != "estado":
                        self.eventos.append(msg)
        except (OSError, ValueError):
            pass
        finally:
            with self.lock:
                self.encerrada = True

    def coletar(self):
        """Devolve (eventos novos, último estado, conexão encerrada?) de forma atômica."""
        with self.lock:
            eventos, self.eventos = self.eventos, []
            return eventos, self.ultimas.get("estado"), self.encerrada

    def enviar(self, msg):
        try:
            self.sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))
            return True
        except (OSError, AttributeError):
            return False

    def fechar(self):
        try:
            self.sock.close()
        except (OSError, AttributeError):
            pass


def novo_ctx():
    return {"ip": "127.0.0.1", "nome": "", "campo": "ip", "erro": "", "meu_id": None,
            "mapa": None, "rodada_msg": None, "inicio_contagem": 0, "estado": None,
            "fim_rodada_msg": None, "fim_msg": None, "pedi_revanche": False}


def main():
    pygame.init()
    tela = pygame.display.set_mode((telas.LARGURA, telas.ALTURA))
    pygame.display.set_caption("Pac-Man Pega-Pega")
    relogio = pygame.time.Clock()
    fontes = telas.criar_fontes()

    con = Conexao()
    ctx = novo_ctx()
    atual = "inicial"

    while True:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                con.fechar()
                pygame.quit()
                sys.exit()
            if ev.type != pygame.KEYDOWN:
                continue

            if atual == "inicial":
                if ev.key == pygame.K_TAB:
                    ctx["campo"] = "nome" if ctx["campo"] == "ip" else "ip"
                elif ev.key == pygame.K_BACKSPACE:
                    ctx[ctx["campo"]] = ctx[ctx["campo"]][:-1]
                elif ev.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    if not ctx["ip"].strip() or not ctx["nome"].strip():
                        ctx["erro"] = "Preencha o IP e o nome"
                    else:
                        try:
                            con.conectar(ctx["ip"].strip(), ctx["nome"].strip())
                            ctx["erro"] = ""
                            atual = "espera"
                        except OSError:
                            ctx["erro"] = "Não foi possível conectar"
                elif ev.unicode and ev.unicode.isprintable() and len(ctx[ctx["campo"]]) < 24:
                    ctx[ctx["campo"]] += ev.unicode

            elif atual == "jogo" and ev.key in TECLAS:
                con.enviar({"tipo": "mover", "dir": TECLAS[ev.key]})

            elif atual == "final" and ev.key == pygame.K_r and not ctx["pedi_revanche"]:
                if con.enviar({"tipo": "revanche"}):
                    ctx["pedi_revanche"] = True

            elif atual == "erro" and ev.key in (pygame.K_RETURN, pygame.K_ESCAPE):
                con.fechar()
                con = Conexao()
                nome, ip = ctx["nome"], ctx["ip"]
                ctx = novo_ctx()
                ctx["nome"], ctx["ip"] = nome, ip
                atual = "inicial"

        if atual != "inicial" and atual != "erro":
            eventos, estado, encerrada = con.coletar()
            for msg in eventos:
                tipo = msg.get("tipo")
                if tipo == "bemvindo":
                    ctx["meu_id"], ctx["mapa"] = msg["id"], msg["mapa"]
                elif tipo == "cheio":
                    ctx["erro"], atual = "Sala cheia", "erro"
                elif tipo == "rodada":
                    ctx.update(rodada_msg=msg, inicio_contagem=time.time(),
                               estado=None, pedi_revanche=False)
                    atual = "contagem"
                elif tipo == "fim_rodada":
                    ctx["fim_rodada_msg"] = msg
                    atual = "fim_rodada"
                elif tipo == "fim":
                    ctx["fim_msg"] = msg
                    atual = "final"
            if estado is not None:
                ctx["estado"] = estado
                if atual == "contagem":
                    atual = "jogo"
            if encerrada and atual != "erro":
                ctx["erro"], atual = "Conexão perdida", "erro"

        desenhar = {
            "inicial": telas.desenhar_inicial,
            "espera": telas.desenhar_espera,
            "contagem": telas.desenhar_contagem,
            "jogo": telas.desenhar_jogo,
            "fim_rodada": telas.desenhar_fim_rodada,
            "final": telas.desenhar_final,
            "erro": telas.desenhar_erro,
        }[atual]
        desenhar(tela, fontes, ctx)
        pygame.display.flip()
        relogio.tick(60)


if __name__ == "__main__":
    main()