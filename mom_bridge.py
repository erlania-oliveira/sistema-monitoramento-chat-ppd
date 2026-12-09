import json
import datetime
from xmlrpc.server import SimpleXMLRPCServer
import pika

RPC_HOST = "0.0.0.0"
RPC_PORT = 8000

RABBITMQ_HOST = "127.0.0.1"
EXCHANGE_NAME = "topico_alertas"

def publicar_alerta(usuario, mensagem, palavras_detectadas):
    try:
        # Conecta ao RabbitMQ
        conexao = pika.BlockingConnection(pika.ConnectionParameters(host=RABBITMQ_HOST))
        canal = conexao.channel()

        # Declara a Exchange do tipo 'fanout' (funciona como Tópico Pub/Sub)
        canal.exchange_declare(exchange=EXCHANGE_NAME, exchange_type='fanout')

        payload = {
            "horario": datetime.datetime.now().strftime("%H:%M:%S"),
            "usuario": usuario,
            "mensagem": mensagem,
            "palavras": palavras_detectadas
        }

        # Publica no tópico (routing_key vazia porque fanout envia a todos os inscritos)
        canal.basic_publish(
            exchange=EXCHANGE_NAME,
            routing_key='',
            body=json.dumps(payload, ensure_ascii=False)
        )
        conexao.close()

        print(f"[MOM] Alerta publicado no tópico '{EXCHANGE_NAME}': {payload}")
        return "Alerta depositado no tópico MOM com sucesso!"
    except Exception as e:
        print(f"[ERRO MOM] {e}")
        return f"Erro ao publicar no MOM: {e}"

if __name__ == "__main__":
    servidor = SimpleXMLRPCServer((RPC_HOST, RPC_PORT), allow_none=True)
    servidor.register_function(publicar_alerta, "publicar_alerta")
    print(f"=== Servidor RPC -> MOM ativo na porta {RPC_PORT} ===")
    print(f"=== Publicando no RabbitMQ ({RABBITMQ_HOST}) -> Exchange '{EXCHANGE_NAME}' ===")
    servidor.serve_forever()