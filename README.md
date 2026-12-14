[readme_md.md](https://github.com/user-attachments/files/36344442/readme_md.md)
# Sistema de Monitoramento de Mensagens de Chat (Sockets, RPC e MOM)

Projeto final da disciplina de **Programação Paralela e Distribuída (PPD)** — Instituto Federal do Ceará (IFCE).

Este sistema implementa um chat multiusuário intermediado por um processo monitor (**Espião**). Toda a comunicação do chat ocorre via **Sockets TCP**. Sempre que uma mensagem contém palavras-chave suspeitas configuradas na interface do Espião, ele aciona um serviço remoto via **XML-RPC**, que publica um alerta em um **Tópico** do **RabbitMQ (MOM)**. O **Mediador**, inscrito nesse tópico no modelo *Publish/Subscribe*, recebe e exibe os alertas em tempo real.

---

## 1. Arquitetura do Sistema

```text
[Usuário 1] <==Sockets (TCP)==> [Espião] ---XML-RPC---> [MOM Bridge] ---> [RabbitMQ (Tópico)] ---> [Mediador]
[Usuário 2] <==Sockets (TCP)====^
```

* **`usuario.py` / `usuario.exe`:** Cliente do chat com interface gráfica (`tkinter`). Conecta-se ao Espião via Sockets TCP.
* **`espiao.py` / `espiao.exe`:** Servidor Sockets do chat. Faz o *broadcast* das mensagens entre os usuários, filtra palavras suspeitas de forma dinâmica e atua como cliente RPC.
* **`mom_bridge.py` / `mom_bridge.exe`:** Servidor XML-RPC que recebe os alertas do Espião e os publica na *exchange* `topico_alertas` (`fanout`) do RabbitMQ.
* **`mediador.py` / `mediador.exe`:** Consumidor (*Subscriber*) inscrito no tópico `topico_alertas` do RabbitMQ, responsável por exibir os alertas detectados.

---

## 2. Pré-requisitos para Executar em Outra Máquina

### Opção A: Executando a partir do Código-Fonte (`.py`)
1. **Python 3.10 ou superior** instalado (com `tkinter` habilitado, padrão no instalador oficial do Windows).
2. **Biblioteca `pika`** (cliente RabbitMQ para Python):
   ```bash
   pip install pika
   ```
3. **Broker RabbitMQ** em execução (localmente ou em uma máquina remota na rede).

### Opção B: Executando pelos Binários Compilados (`.exe` no Windows)
1. Não é necessário ter Python instalado na máquina cliente/servidora.
2. Apenas o **Broker RabbitMQ** precisa estar acessível (localmente ou na rede).

---

## 3. Como Subir o RabbitMQ (Broker MOM)

Na máquina que hospedará o RabbitMQ, suba o serviço via **Docker** (recomendado):

```bash
docker run -d --name rabbitmq-ppd -p 5672:5672 -p 15672:15672 rabbitmq:3-management
```

* **Porta `5672`:** Comunicação AMQP utilizada pelo `mom_bridge` e pelo `mediador`.
* **Porta `15672`:** Painel web de gerenciamento (`http://localhost:15672`, usuário/senha padrão: `guest` / `guest`).

*(Caso não utilize Docker, instale o Erlang e o RabbitMQ Server nativamente na máquina).*

---

## 4. Configuração de Rede (Para Execução em Máquinas Diferentes)

Por padrão, todos os módulos estão configurados para rodar na mesma máquina (`127.0.0.1`). Caso distribua os componentes em computadores diferentes na mesma rede local, altere os endereços IP no topo dos respectivos arquivos `.py` antes de executar:

1. **No `usuario.py`:** Altere `HOST` para o IP da máquina onde o **Espião** está rodando:
   ```python
   HOST = '192.168.X.X'  # IP do Espião
   PORT = 5000
   ```
2. **No `espiao.py`:** Altere `URL_RPC_MOM` para o IP da máquina onde o **MOM Bridge** está rodando:
   ```python
   URL_RPC_MOM = "http://192.168.X.X:8000/"  # IP do MOM Bridge
   ```
3. **No `mom_bridge.py` e no `mediador.py`:** Altere `RABBITMQ_HOST` para o IP da máquina onde o **RabbitMQ** está hospedado:
   ```python
   RABBITMQ_HOST = "192.168.X.X"  # IP do servidor RabbitMQ
   ```

> **Nota sobre Firewall:** Certifique-se de que as portas **5000** (Sockets), **8000** (RPC) e **5672** (RabbitMQ) estejam liberadas no firewall das máquinas servidoras.

---

## 5. Passo a Passo para Execução

Siga rigorosamente a ordem abaixo para evitar erros de conexão:

### Passo 1: Iniciar o RabbitMQ
Garanta que o contêiner ou serviço do RabbitMQ esteja ativo:
```bash
docker start rabbitmq-ppd
```

### Passo 2: Iniciar a Ponte RPC $\rightarrow$ MOM
Em um terminal, inicie o servidor RPC (ou execute `dist/mom_bridge.exe`):
```bash
python mom_bridge.py
```
*Saída esperada:* `=== Servidor RPC -> MOM ativo na porta 8000 ===`

### Passo 3: Iniciar o Mediador (Subscriber)
Em outro terminal, abra a interface do Mediador (ou execute `dist/mediador.exe`):
```bash
python mediador.py
```
*Saída esperada:* A janela abrirá exibindo em verde: `Inscrito no tópico 'topico_alertas' (Fila: amq.gen-...)`.

### Passo 4: Iniciar o Espião (Servidor Chat + Filtro)
Em outro terminal, inicie o Espião (ou execute `dist/espiao.exe`):
```bash
python espiao.py
```
*Saída esperada:* A janela abrirá registrando: `[Sistema] Espião escutando Sockets na porta 5000...`.

### Passo 5: Iniciar os Usuários do Chat
Abra **duas ou mais instâncias** do cliente de chat (ou execute `dist/usuario.exe` duas vezes):
```bash
python usuario.py
```
* Digite um nome de usuário em cada janela (ex.: `Maria` e `Tom`).

---

## 6. Roteiro de Teste

1. **Conversa Normal:** Envie uma mensagem comum entre os usuários (ex.: `"Olá, tudo bem?"`). Ela aparecerá nas telas de todos os usuários e no log do Espião como `[Normal]`.
2. **Detecção de Palavra Suspeita:** Envie uma mensagem contendo uma palavra cadastrada na lista do Espião (padrão: `bomba`, `ataque`, `senha`, `vazamento`, ex.: `"Qual é a senha do servidor?"`).
   * O **Espião** destacará a mensagem em vermelho (`[ALERTA - ['senha']]`) e confirmará o envio via RPC.
   * O **Mediador** receberá a notificação via RabbitMQ e exibirá o alerta detalhado com horário, remetente, palavra detectada e conteúdo da mensagem.
3. **Cadastro Dinâmico:** Na coluna direita da janela do Espião, digite uma nova palavra (ex.: `sigilo`), clique em **Adicionar Palavra** e envie uma mensagem contendo essa palavra no chat para validar a atualização em tempo real.
