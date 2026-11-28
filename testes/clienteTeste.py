import json
import socket
import threading


def ouvir(arquivo):
    for linha in arquivo:
        print("recebido:", linha.strip()[:150])
    print("conexão encerrada pelo servidor")


sock = socket.create_connection(("127.0.0.1", 5000))
arquivo = sock.makefile("r", encoding="utf-8")
threading.Thread(target=ouvir, args=(arquivo,), daemon=True).start()


def enviar(msg):
    sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))


enviar({"tipo": "nome", "nome": input("Seu nome: ")})
while True:
    direcao = input("Direção (UP, DOWN, LEFT, RIGHT) ou sair: ")
    if direcao == "sair":
        break
    enviar({"tipo": "mover", "dir": direcao.upper()})
sock.close()
