import socket
import threading
import xmlrpc.client
import tkinter as tk
from tkinter import scrolledtext, messagebox

HOST_SOCKET = '0.0.0.0'
PORT_SOCKET = 5000

# Endereço do servidor RPC que faz ponte com o RabbitMQ
URL_RPC_MOM = "http://127.0.0.1:8000/"

class EspiaoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Espião - Monitoramento de Chat (Sockets + RPC)")
        self.root.geometry("700x500")

        self.clientes = {}  # {conn: nome_usuario}
        self.lock_clientes = threading.Lock()
        self.palavras_suspeitas = ["bomba", "ataque", "senha", "vazamento"]

        self._montar_interface()
        self._iniciar_servidor_socket()

    def _montar_interface(self):
        # Frame principal dividido em 2 colunas: Esquerda (Log do Chat) e Direita (Palavras Suspeitas)
        frame_main = tk.Frame(self.root)
        frame_main.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # --- Coluna Esquerda: Monitoramento ---
        frame_esq = tk.Frame(frame_main)
        frame_esq.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        tk.Label(frame_esq, text="Tráfego Interceptado do Chat:", font=("Arial", 10, "bold")).pack(anchor="w")
        self.log_area = scrolledtext.ScrolledText(frame_esq, wrap=tk.WORD, state='disabled', font=("Consolas", 10))
        self.log_area.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        self.log_area.tag_config("alerta", foreground="red", font=("Consolas", 10, "bold"))
        self.log_area.tag_config("sistema", foreground="blue")

        # --- Coluna Direita: Palavras Suspeitas ---
        frame_dir = tk.Frame(frame_main, width=220)
        frame_dir.pack(side=tk.RIGHT, fill=tk.Y)
        frame_dir.pack_propagate(False)

        tk.Label(frame_dir, text="Palavras Suspeitas:", font=("Arial", 10, "bold")).pack(anchor="w")

        self.listbox_palavras = tk.Listbox(frame_dir, font=("Arial", 10))
        self.listbox_palavras.pack(fill=tk.BOTH, expand=True, pady=5)
        for p in self.palavras_suspeitas:
            self.listbox_palavras.insert(tk.END, p)

        self.entry_palavra = tk.Entry(frame_dir, font=("Arial", 10))
        self.entry_palavra.pack(fill=tk.X, pady=(0, 5))
        self.entry_palavra.bind("<Return>", lambda e: self.adicionar_palavra())

        tk.Button(frame_dir, text="Adicionar Palavra", command=self.adicionar_palavra, bg="#1565c0", fg="white").pack(fill=tk.X, pady=(0, 3))
        tk.Button(frame_dir, text="Remover Selecionada", command=self.remover_palavra, bg="#c62828", fg="white").pack(fill=tk.X)

    def registrar_log(self, texto, tag=None):
        self.log_area.config(state='normal')
        self.log_area.insert(tk.END, texto + "\n", tag)
        self.log_area.yview(tk.END)
        self.log_area.config(state='disabled')

    def adicionar_palavra(self):
        nova = self.entry_palavra.get().strip().lower()
        if nova and nova not in self.palavras_suspeitas:
            self.palavras_suspeitas.append(nova)
            self.listbox_palavras.insert(tk.END, nova)
            self.entry_palavra.delete(0, tk.END)
            self.registrar_log(f"[Config] Palavra suspeita adicionada: '{nova}'", "sistema")

    def remover_palavra(self):
        selecao = self.listbox_palavras.curselection()
        if selecao:
            idx = selecao[0]
            palavra = self.listbox_palavras.get(idx)
            self.palavras_suspeitas.remove(palavra)
            self.listbox_palavras.delete(idx)
            self.registrar_log(f"[Config] Palavra suspeita removida: '{palavra}'", "sistema")

    def _iniciar_servidor_socket(self):
        self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_sock.bind((HOST_SOCKET, PORT_SOCKET))
        self.server_sock.listen(10)
        self.registrar_log(f"[Sistema] Espião escutando Sockets na porta {PORT_SOCKET}...", "sistema")

        threading.Thread(target=self._aceitar_conexoes, daemon=True).start()

    def _aceitar_conexoes(self):
        while True:
            try:
                conn, addr = self.server_sock.accept()
                threading.Thread(target=self._gerenciar_cliente, args=(conn, addr), daemon=True).start()
            except:
                break

    def _gerenciar_cliente(self, conn, addr):
        nome = "Desconhecido"
        try:
            nome = conn.recv(1024).decode('utf-8').strip()
            with self.lock_clientes:
                self.clientes[conn] = nome

            self.registrar_log(f"[Conexão] {nome} ({addr[0]}) entrou no chat.", "sistema")
            self._broadcast(f"*** {nome} entrou no chat ***", remetente=None)

            while True:
                dados = conn.recv(1024)
                if not dados:
                    break
                mensagem = dados.decode('utf-8')
                texto_formatado = f"{nome}: {mensagem}"

                # 1. Repassa a mensagem para todos os usuários no chat
                self._broadcast(texto_formatado, remetente=conn)

                # 2. Analisa se contém palavra suspeita
                encontradas = [p for p in self.palavras_suspeitas if p in mensagem.lower()]
                if encontradas:
                    self.registrar_log(f"[ALERTA - {encontradas}] {texto_formatado}", "alerta")
                    # Envia via RPC para o MOM em uma thread separada para não travar o chat
                    threading.Thread(
                        target=self._notificar_mom_via_rpc,
                        args=(nome, mensagem, encontradas),
                        daemon=True
                    ).start()
                else:
                    self.registrar_log(f"[Normal] {texto_formatado}")

        except Exception as e:
            pass
        finally:
            with self.lock_clientes:
                if conn in self.clientes:
                    del self.clientes[conn]
            conn.close()
            self.registrar_log(f"[Desconexão] {nome} saiu do chat.", "sistema")
            self._broadcast(f"*** {nome} saiu do chat ***", remetente=None)

    def _broadcast(self, texto, remetente=None):
        with self.lock_clientes:
            for c in list(self.clientes.keys()):
                try:
                    c.sendall(texto.encode('utf-8'))
                except:
                    pass

    def _notificar_mom_via_rpc(self, usuario, mensagem, palavras):
        try:
            proxy = xmlrpc.client.ServerProxy(URL_RPC_MOM)
            resposta = proxy.publicar_alerta(usuario, mensagem, ", ".join(palavras))
            self.registrar_log(f"[RPC -> MOM] Resposta: {resposta}", "sistema")
        except Exception as e:
            self.registrar_log(f"[ERRO RPC] Falha ao contatar servidor MOM: {e}", "alerta")

if __name__ == "__main__":
    root = tk.Tk()
    app = EspiaoApp(root)
    root.mainloop()