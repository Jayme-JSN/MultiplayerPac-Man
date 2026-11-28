import socket 
import json
import threading
import os

PORTA = 5000
HOST = "0.0.0.0"
ARQUIVO_MAPA = "mapaExemplo.txt"
DIRECOES = ("UP", "DOWN", "LEFT", "RIGHT")

def carregarMapa():
    pasta = os.path.dirname(os.path.abspath(__file__))
    caminho = os.path.join(pasta, ARQUIVO_MAPA)
    with open(caminho, encoding="utf-8") as arquivo:
        return [linha.rstrip("\r\n") for linha in arquivo if linha.strip()]

MAPA = carregarMapa()

jogadores = {}
lock = threading.Lock()

def enviar(sock, msg):
    try:
        sock.sendall((json.dumps(msg)+"\n").encode("utf-8"))
        return True
    except OSError:
        return False

def lerJogador(idJogador, sock):
    arquivo = sock.makefile("r", encoding="utf-8")
    try:
        for linha in arquivo:
            try:
                msg = json.loads(linha)
            except json.JSONDecodeError:
                continue
            tipo = msg.get("tipo")
            with lock:
                if tipo == "nome":
                    jogadores[idJogador]["nome"] = msg.get("nome", "")
                elif tipo == "mover" and msg.get("dir") in DIRECOES:
                    jogadores[idJogador]["dir"] = msg["dir"]
                elif tipo == "revanche":
                    jogadores[idJogador]["revanche"] = True
            if tipo == "mover":
                print(f"{idJogador} mover {msg.get('dir')}")
    except OSError:
        pass
    finally:
        with lock:
            jogadores.pop(idJogador, None)
        sock.close()
        print(f"{idJogador} saiu")

def aceitar(servidor):
    while True:
        sock, endereco = servidor.accept()
        with lock:
            lotado = len(jogadores) >= 2
            if not lotado:
                idJogador = "J1" if "J1" not in jogadores else "J2"
                jogadores[idJogador] = {"sock": sock, "nome": "", "dir": None, "revanche": False}
        if lotado:
            enviar(sock, {"tipo": "cheio"})
            sock.close()
            print(f"Conexão recusada (sala cheia): {endereco[0]}")
            continue
        print(f"{idJogador} entrou ({endereco[0]})")
        enviar(sock, {"tipo": "bemvindo", "id": idJogador, "mapa": MAPA})
        threading.Thread(target=lerJogador, args=(idJogador, sock), daemon=True).start()


def iniciarServidor():
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind((HOST, PORTA))
    servidor.listen()
    print(f"Servidor ouvindo na porta {PORTA}")
    return servidor


if __name__ == "__main__":
    servidor = iniciarServidor()
    aceitar(servidor)
