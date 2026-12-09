import json
import threading
import tkinter as tk
from tkinter import scrolledtext
import pika

RABBITMQ_HOST = "127.0.0.1"
EXCHANGE_NAME = "topico_alertas"

class MediadorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Mediador - Central de Alertas (MOM Subscriber)")
        self.root.geometry("550x420")

        # Cabeçalho
        header = tk.Label(
            self.root,
            text="Notificações de Mensagens Suspeitas (Tópico MOM)",
            font=("Arial", 11, "bold"),
            bg="#b71c1c",
            fg="white",
            pady=8
        )
        header.pack(fill=tk.X)

        # Status da inscrição
        self.lbl_status = tk.Label(self.root, text="Conectando ao RabbitMQ...", fg="blue", font=("Arial", 9))
        self.lbl_status.pack(anchor="w", padx=10, pady=(5, 0))

        # Área de alertas
        self.alert_area = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, state='disabled', font=("Consolas", 10))
        self.alert_area.pack(padx=10, pady=10, fill=tk.BOTH, expand=True)
        self.alert_area.tag_config("destaque", foreground="#b71c1c", font=("Consolas", 10, "bold"))

        # Inicia o consumidor MOM em uma thread separada para não travar a interface
        threading.Thread(target=self._iniciar_subscriber, daemon=True).start()

    def adicionar_alerta(self, dados):
        self.alert_area.config(state='normal')
        self.alert_area.insert(tk.END, f"[{dados['horario']}] ALERTA DETECTADO!\n", "destaque")
        self.alert_area.insert(tk.END, f"  Usuário : {dados['usuario']}\n")
        self.alert_area.insert(tk.END, f"  Palavras: {dados['palavras']}\n")
        self.alert_area.insert(tk.END, f"  Mensagem: \"{dados['mensagem']}\"\n")
        self.alert_area.insert(tk.END, "-" * 55 + "\n")
        self.alert_area.yview(tk.END)
        self.alert_area.config(state='disabled')

    def _iniciar_subscriber(self):
        try:
            conexao = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
            canal = conexao.channel()

            # Garante que o tópico (exchange fanout) existe
            canal.exchange_declare(exchange=EXCHANGE_NAME, exchange_type='fanout')

            # Cria uma fila exclusiva para este mediador e vincula ao tópico
            resultado = canal.queue_declare(queue='', exclusive=True)
            nome_fila = resultado.method.queue
            canal.queue_bind(exchange=EXCHANGE_NAME, queue=nome_fila)

            self.lbl_status.config(text=f"Inscrito no tópico '{EXCHANGE_NAME}' (Fila: {nome_fila})", fg="green")

            def callback(ch, method, properties, body):
                dados = json.loads(body.decode('utf-8'))
                self.root.after(0, self.adicionar_alerta, dados)

            canal.basic_consume(queue=nome_fila, on_message_callback=callback, auto_ack=True)
            canal.start_consuming()
        except Exception as e:
            self.lbl_status.config(text=f"Erro ao conectar no RabbitMQ: {e}", fg="red")

if __name__ == "__main__":
    root = tk.Tk()
    app = MediadorApp(root)
    root.mainloop()