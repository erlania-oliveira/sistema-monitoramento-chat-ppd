import socket
import threading
import tkinter as tk
from tkinter import scrolledtext, simpledialog, messagebox

HOST = '127.0.0.1'  # IP do Espião
PORT = 5000

class ChatUsuarioApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Chat - Usuário")
        self.root.geometry("450x500")

        # Solicita o nome do usuário ao abrir
        self.nome = simpledialog.askstring("Identificação", "Digite seu nome de usuário:", parent=self.root)
        if not self.nome:
            self.root.destroy()
            return

        self.root.title(f"Chat - {self.nome}")

        # Área de exibição das mensagens
        self.chat_area = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, state='disabled', font=("Arial", 10))
        self.chat_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)

        # Frame inferior para digitar e enviar
        frame_bottom = tk.Frame(self.root)
        frame_bottom.pack(padx=10, pady=(0, 10), fill=tk.X)

        self.entry_msg = tk.Entry(frame_bottom, font=("Arial", 11))
        self.entry_msg.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 5))
        self.entry_msg.bind("<Return>", self.enviar_mensagem)

        self.btn_enviar = tk.Button(frame_bottom, text="Enviar", command=self.enviar_mensagem, bg="#2e7d32", fg="white", font=("Arial", 10, "bold"))
        self.btn_enviar.pack(side=tk.RIGHT)

        # Conexão Socket com o Espião
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.sock.connect((HOST, PORT))
            self.sock.sendall(self.nome.encode('utf-8'))
        except Exception as e:
            messagebox.showerror("Erro de Conexão", f"Não foi possível conectar ao Espião ({HOST}:{PORT}).\n{e}")
            self.root.destroy()
            return

        # Thread para receber mensagens continuamente
        self.rodando = True
        thread_rx = threading.Thread(target=self.receber_mensagens, daemon=True)
        thread_rx.start()

        self.root.protocol("WM_DELETE_WINDOW", self.fechar)

    def adicionar_texto(self, texto):
        self.chat_area.config(state='normal')
        self.chat_area.insert(tk.END, texto + "\n")
        self.chat_area.yview(tk.END)
        self.chat_area.config(state='disabled')

    def receber_mensagens(self):
        while self.rodando:
            try:
                dados = self.sock.recv(1024)
                if not dados:
                    self.adicionar_texto("[Sistema] Desconectado do servidor.")
                    break
                self.adicionar_texto(dados.decode('utf-8'))
            except:
                break

    def enviar_mensagem(self, event=None):
        msg = self.entry_msg.get().strip()
        if msg:
            try:
                self.sock.sendall(msg.encode('utf-8'))
                self.entry_msg.delete(0, tk.END)
            except Exception as e:
                messagebox.showerror("Erro", f"Falha ao enviar mensagem: {e}")

    def fechar(self):
        self.rodando = False
        try:
            self.sock.close()
        except:
            pass
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    app = ChatUsuarioApp(root)
    root.mainloop()