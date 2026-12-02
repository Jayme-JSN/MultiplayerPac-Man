
import json
import random
import socket
import sys

PORTA = 5000
DIRECOES = ["UP", "DOWN", "LEFT", "RIGHT"]
ESTADOS_ENTRE_ESCOLHAS = 8   # a 20 estados/s, escolhe nova direcao a cada ~0,4 s

MOTIVOS = {
    "capturado": "o Fantasma pegou o Pac-Man",
    "pastilhas": "o Pac-Man comeu todas as pastilhas",
    "tempo": "tempo esgotado",
    "desconexao": "o outro jogador saiu",
}


def enviar(sock, msg):
    sock.sendall((json.dumps(msg) + "\n").encode("utf-8"))


def conectar(ip):
    # mesmo esquema do cliente.py: timeout so para conectar
    sock = socket.create_connection((ip, PORTA), timeout=3)
    sock.settimeout(None)
    return sock


def main():
    nome = (sys.argv[1].strip() if len(sys.argv) > 1 else "") or f"Bot{random.randint(1, 99)}"
    ip = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"

    try:
        sock = conectar(ip)
    except OSError:
        print(f"Nao foi possivel conectar em {ip}:{PORTA}. O servidor esta rodando?")
        return

    arquivo = sock.makefile("r", encoding="utf-8")
    enviar(sock, {"tipo": "nome", "nome": nome})
    print(f"Bot '{nome}' conectado em {ip}:{PORTA}", flush=True)

    meu_id = None
    contador = 0
    try:
        for linha in arquivo:
            try:
                msg = json.loads(linha)
            except json.JSONDecodeError:
                continue
            tipo = msg.get("tipo")

            if tipo == "estado":                       # 20 por segundo: so decide
                if contador % ESTADOS_ENTRE_ESCOLHAS == 0:
                    enviar(sock, {"tipo": "mover", "dir": random.choice(DIRECOES)})
                contador += 1

            elif tipo == "bemvindo":
                meu_id = msg.get("id")
                print(f"Entrei como {meu_id}. Esperando o outro jogador...", flush=True)
            elif tipo == "cheio":
                print("Sala cheia: ja ha 2 jogadores.", flush=True)
                break
            elif tipo == "rodada":
                contador = 0                           # primeira direcao no 1o estado
                papeis = msg.get("papeis", {})
                papel = "Pac-Man" if papeis.get("pacman") == meu_id else "Fantasma"
                print(f"Rodada {msg.get('rodada')}: sou o {papel} (contagem {msg.get('contagem')} s)",
                      flush=True)
            elif tipo == "fim_rodada":
                vencedor = msg.get("vencedor_rodada")
                resultado = ("empate" if vencedor == "empate"
                             else "ganhei" if vencedor == meu_id else "perdi")
                print(f"Fim da rodada {msg.get('rodada')}: {MOTIVOS.get(msg.get('motivo'), msg.get('motivo'))}"
                      f" -> {resultado}", flush=True)
            elif tipo == "fim":
                print(f"Fim da partida: vencedor {msg.get('vencedor')}, vitorias {msg.get('vitorias')}",
                      flush=True)
                break
    except (KeyboardInterrupt, OSError):
        pass
    finally:
        sock.close()
        print("Bot desconectado", flush=True)


if __name__ == "__main__":
    main()
