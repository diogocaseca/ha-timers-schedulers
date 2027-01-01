<img src="custom_components/timers_schedulers/brand/icon.png" alt="" width="96">

# Timers & Schedulers

Integração para o Home Assistant que avisa você com uma mensagem no fim de um
**timer** ou em um **agendamento**, nos celulares e nas caixas de som.
Os timers e agendamentos **não se perdem** quando o Home Assistant reinicia.

## Instalação

**HACS:** menu ⋮ → *Repositórios personalizados* → adicione
`https://github.com/diogocaseca/ha-timers-schedulers` com o tipo *Integração* e
instale **Timers & Schedulers**.

**Manual:** copie `custom_components/timers_schedulers` para a pasta
`custom_components` da sua configuração.

Depois reinicie o Home Assistant e vá em *Configurações → Dispositivos e
serviços → Adicionar integração → Timers & Schedulers*.

## Configuração

| Campo | Descrição |
| --- | --- |
| Celulares | Ações `notify.*` (ex.: `notify.mobile_app_meu_celular`) ou entidades notify |
| Caixas de som | Entidades `media_player` que falam a mensagem |
| Voz | Entidade `tts`, obrigatória quando há caixas de som |
| Início / fim do silêncio | Nesse período só os celulares recebem. Pode atravessar a meia-noite (22:00 às 07:00) |

Tudo pode ser alterado depois em *Configurar*, e vale também para os timers que
já estão rodando.

## Card

O card é carregado pela própria integração, sem cadastrar recurso. Depois de
instalar, recarregue a página, edite o dashboard e adicione **Timers &
Schedulers**, ou use:

```yaml
type: custom:timers-schedulers-card
title: Timers e agendamentos # opcional
max_items: 10 # opcional: máximo de itens na lista (padrão: 10)
```

Ele mostra quantos timers e agendamentos existem, lista cada um (mensagem,
data e hora, tempo restante e destino), e permite criar e cancelar.

Clique na quantidade de timers ou de agendamentos para mostrar só aquele tipo, e
clique de novo para voltar a ver todos. A lista mostra os próximos a vencer, até
o limite de `max_items`, que vale para o tipo filtrado.

- **Timer:** horas e/ou minutos.
- **Agendar:** horário e, se quiser, a data. Sem data, vale a próxima vez que o
  relógio chegar ao horário: hoje, ou amanhã se já passou.
- **Receber em:** celular e caixas de som, ou só no celular.

## Ações

```yaml
action: timers_schedulers.start_timer
data:
  hours: 1
  minutes: 30
  message: Tirar o bolo do forno
```

```yaml
action: timers_schedulers.schedule
data:
  date: "2027-01-05" # opcional
  time: "14:30"
  message: Dentista
  speakers: false # opcional: só no celular
```

`timers_schedulers.list` retorna os pendentes e `timers_schedulers.cancel`
cancela pelo `id`. As duas ações acima também retornam o `id` criado.

O dispositivo da integração traz ainda entidades equivalentes ao card (horas,
minutos, data, mensagem, botões e sensores), para usar em outros cards.

## O que acontece se o Home Assistant reiniciar

- Cada timer ou agendamento é gravado em disco no momento em que é criado.
- O tempo continua contando com o Home Assistant desligado.
- O que venceu nesse período é entregue logo após a inicialização. O título da
  notificação mostra o horário original.
- Um celular ou caixa de som indisponível é aguardado por até 60 segundos, sem
  atrasar os outros.
- Se nenhum destino receber, a mensagem vira uma notificação no próprio Home
  Assistant.
- Se ele desligar no meio de uma entrega, a mensagem pode se repetir.

Remover a integração apaga os timers e agendamentos.

## Desenvolvimento

```bash
pip install -r requirements_test.txt
pytest
```

## Licença

[MIT](LICENSE)
