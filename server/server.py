import socket 
import json
import threading
import os
import regras
import time

PORTA = 5000
HOST = "0.0.0.0"
ARQUIVO_MAPA = "mapaExemplo.txt"
TICKS_POR_SEGUNDO = 20
TICKS_POR_PASSO_PACMAN = 4
TICKS_POR_PASSO_FANTASMA = 4
DURACAO_RODADA = 90
CONTAGEM_REGRESSIVA = 3
PAUSA_ENTRE_RODADAS = 3

LIMITE_TICKS = DURACAO_RODADA * TICKS_POR_SEGUNDO
DURACAO_TICK = 1 / TICKS_POR_SEGUNDO

PASTA = os.path.dirname(os.path.abspath(__file__))
MAPA = regras.carregar_mapa(os.path.join(PASTA, ARQUIVO_MAPA))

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
                #msg = {"tipo": "mover", "dir": "UP"} converte o JSON p/ o formato chave-valor do python
            except json.JSONDecodeError:
                continue
            if not isinstance(msg, dict):
                continue
            tipo = msg.get("tipo")
            with lock:
                if tipo == "nome":
                    jogadores[idJogador]["nome"] = msg.get("nome", "")
                elif tipo == "mover" and msg.get("dir") in regras.DIRECOES:
                    jogadores[idJogador]["dir"] = msg["dir"]
            if tipo == "mover":
                if msg.get("dir") in regras.DIRECOES:
                    print(f"{idJogador} mover {msg['dir']}")
                else:
                    print(f"{idJogador} mover ignorado (direção inválida): {msg.get('dir')}")
    except OSError:
        pass
    finally:
        with lock:
            jogadores.pop(idJogador, None)
        sock.close()
        print(f"{idJogador} saiu")

def aceitar(servidor):
    while True:
        try:
            sock, endereco = servidor.accept()
        except socket.timeout:
            continue
        sock.settimeout(None)
        with lock:
            lotado = len(jogadores) >= 2
            if not lotado:
                idJogador = "J1" if "J1" not in jogadores else "J2"
                jogadores[idJogador] = {"sock": sock, "nome": "", "dir": None}
        if lotado:
            enviar(sock, {"tipo": "cheio"})
            sock.close()
            print(f"Conexão recusada (sala cheia): {endereco[0]}")
            continue
        print(f"{idJogador} entrou ({endereco[0]})")
        enviar(sock, {"tipo": "bemvindo", "id": idJogador, "mapa": list(MAPA.linhas)})
        threading.Thread(target=lerJogador, args=(idJogador, sock), daemon=True).start()


def iniciarServidor():
    #cria o socket do servidor(AF_INET = IPv4, SOCK_STREAM = TCP)
    servidor = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    servidor.bind((HOST, PORTA))
    servidor.listen()
    servidor.settimeout(1)
    print(f"Servidor ouvindo na porta {PORTA}")
    return servidor

def enviarATodos(msg):
    with lock:
        conexoes = [j["sock"] for j in jogadores.values()]
    for sock in conexoes:
        enviar(sock, msg)

#devolve a ultima direção pedida por cada jogador desde o tick anterior, é a válida.
def consumirDirecoes():
    with lock:
        direcoes = {idJogador: j["dir"] for idJogador, j in jogadores.items()}
        #exemplo: {"J1": "UP", "J2": None}
        for j in jogadores.values():
            j["dir"] = None
    return direcoes

def esperarJogadores():
    while True:
        with lock:
            prontos = len(jogadores) == 2 and all(j["nome"] for j in jogadores.values())
        if prontos:
            return
        time.sleep(0.1)

def jogarRodada(numero):
    papeis = regras.papeis_da_rodada(numero)
    with lock:
        nomes = {idJogador: j["nome"] for idJogador, j in jogadores.items()}
    print(f"Rodada {numero} começando: Pac-Man = {papeis['pacman']}, Fantasma = {papeis['fantasma']}")
    enviarATodos({"tipo": "rodada", "rodada": numero, "papeis": papeis,
                  "nomes": nomes, "contagem": CONTAGEM_REGRESSIVA})
    time.sleep(CONTAGEM_REGRESSIVA)

    estado = regras.novo_estado(MAPA)
    consumirDirecoes()
    proximoTick = time.monotonic()
    while estado.resultado is None:
        with lock:
            alguemSaiu = len(jogadores) < 2
        if alguemSaiu:
            print("Um jogador saiu no meio da rodada")
            return None

        direcoes = consumirDirecoes()
        estado = regras.aplicar_pedidos(estado,
                                        direcoes.get(papeis["pacman"]),
                                        direcoes.get(papeis["fantasma"]))
        estado = regras.processar_tick(estado, MAPA,
                                       passo_pacman=TICKS_POR_PASSO_PACMAN,
                                       passo_fantasma=TICKS_POR_PASSO_FANTASMA,
                                       limite_ticks=LIMITE_TICKS)
        enviarATodos(regras.estado_para_mensagem(estado, DURACAO_RODADA, TICKS_POR_SEGUNDO))

        proximoTick += DURACAO_TICK
        espera = proximoTick - time.monotonic()
        if espera > 0:
            time.sleep(espera)

    resultado = estado.resultado
    vencedor = regras.vencedor_da_rodada(papeis, resultado)
    enviarATodos({"tipo": "fim_rodada", "rodada": numero,
                  "motivo": resultado.motivo, "vencedor_rodada": vencedor})
    print(f"Rodada {numero} terminou: {resultado.motivo}, vencedor: {vencedor}")
    return vencedor

def encerrarPorDesconexao(numero, vencedores):
    with lock:
        quemFicou = list(jogadores.keys())
    if not quemFicou:
        print("Os dois jogadores saíram: partida encerrada")
        return
    vencedor = quemFicou[0]
    enviarATodos({"tipo": "fim_rodada", "rodada": numero,
                  "motivo": "desconexao", "vencedor_rodada": vencedor})
    _, vitorias = regras.vencedor_da_partida(vencedores + [vencedor])
    enviarATodos({"tipo": "fim", "vencedor": vencedor, "vitorias": vitorias})
    print(f"{vencedor} venceu a partida: o outro jogador saiu")

def jogarPartida():
    vencedores = []
    for numero in (1, 2):
        if numero == 2:
            time.sleep(PAUSA_ENTRE_RODADAS)
        vencedor = jogarRodada(numero)
        if vencedor is None:
            encerrarPorDesconexao(numero, vencedores)
            return
        vencedores.append(vencedor)

    vencedorPartida, vitorias = regras.vencedor_da_partida(vencedores)
    enviarATodos({"tipo": "fim", "vencedor": vencedorPartida, "vitorias": vitorias})
    print(f"Fim da partida: vencedor {vencedorPartida}, vitórias {vitorias}")


def esperarSalaVazia():
    while True:
        with lock:
            vazia = len(jogadores) == 0
        if vazia:
            return
        time.sleep(0.1)

def gerenciarPartida():
    while True:
        esperarJogadores()
        print("Dois jogadores conectados: a partida vai começar")
        jogarPartida()
        print("Esperando os jogadores saírem da sala")
        esperarSalaVazia()
        print("Sala vazia: esperando novos jogadores")

if __name__ == "__main__":
    servidor = iniciarServidor()
    threading.Thread(target=gerenciarPartida, daemon=True).start()
    aceitar(servidor)
