import json
import socket
import sys
import time

nome = sys.argv[1] if len(sys.argv) > 1 else "teste"
direcao = sys.argv[2].upper() if len(sys.argv) > 2 else None

sock = socket.create_connection(("127.0.0.1", 5000))
arquivo = sock.makefile("r", encoding="utf-8")


def enviar(msg):
    sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))


enviar({"tipo": "nome", "nome": nome})

contador = 0
inicio = time.monotonic()
primeiroEstado = True
for linha in arquivo:
    msg = json.loads(linha)
    tipo = msg["tipo"]
    if tipo != "estado":
        print(tipo, {chave: valor for chave, valor in msg.items() if chave != "mapa"}, flush=True)
        if tipo == "rodada":
            primeiroEstado = True
        if tipo == "fim":
            break
        continue
    if primeiroEstado:
        inicio = time.monotonic()
        if direcao:
            enviar({"tipo": "mover", "dir": direcao})
        primeiroEstado = False
    contador += 1
    agora = time.monotonic()
    if agora - inicio >= 1:
        print(f"{contador} estados em {agora - inicio:.1f}s | tempo {msg['tempo']}"
              f" | pacman ({msg['pacman']['x']},{msg['pacman']['y']})"
              f" | fantasma ({msg['fantasma']['x']},{msg['fantasma']['y']})"
              f" | pastilhas {len(msg['pastilhas'])}", flush=True)
        contador = 0
        inicio = agora
sock.close()