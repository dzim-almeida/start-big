# Maquininha de cartão integrada ao StartBig: briefing para debate

> 24/12/2026, branch `feat/maquininha-cielo`. Nada decidido nem implementado: é ponto de
> partida para o Alan debater com o André. Preços vêm de sites de revenda, não de tabela
> oficial.

## O pedido

Um cliente usa uma **Cielo por USB** (um pinpad) configurada como **TEF**. Hoje ele paga
**R$ 350/mês** à central do sistema antigo, e isso provavelmente inclui sistema, suporte e
TEF. O plano do StartBig custa **R$ 200/mês**.

## O que o ERP já tem

- `FormaPagamento.tipo_integracao` (TEF / POS / NAO_SE_APLICA), que já vai para o `tpIntegra` da nota.
- `bandeira_cartao` no pagamento e `detalhes` (JSON) para NSU/autorização.
- `dias_para_receber`, conta de destino e conciliação com a operadora.

Falta só a conversa com a maquininha.

## Os dois tipos de maquininha

| | Pinpad USB (TEF) | Maquininha inteligente na nuvem |
|---|---|---|
| Exemplo | o cliente atual | Cielo Smart (integração remota / Order Manager), Mercado Pago Point |
| Onde o cartão é lido | pinpad ligado no PC | na maquininha, que vai direto à operadora |
| Intermediário | casa de TEF (SiTef, PayGo): **cerca de R$ 135–200/mês por caixa** | nenhum |
| Pode passar pela plataforma? | **Não compensa:** o dado do cartão passaria pelo nosso servidor, com exigência PCI, auditoria e o trabalho de uma casa de TEF | **Sim:** a plataforma só manda o valor e recebe "pago" + NSU + bandeira |

Existe também o **Cielo Conecta**: o pinpad fala direto com a Cielo, sem casa de TEF.
Serve só para Cielo. Ainda falta confirmar o preço, a compatibilidade do pinpad do
cliente e se a autorização passa ou não pelo nosso servidor.

## A ideia: um "meio de campo" de pagamentos na plataforma web

```
ERP (caixa) → Plataforma StartBig → Cielo / Stone / Mercado Pago / ...
```

- O ERP só sabe dizer "cobra R$ X em N vezes" e perguntar "foi pago?". Fala sempre do mesmo jeito.
- A plataforma tem **um adaptador por operadora**, todos com a mesma interface.
- Entra uma operadora nova: mexe só na plataforma, **sem instalador novo**.
- Também ficam na plataforma: credenciais da operadora por cliente (cifradas), liga/desliga
  por licença, registro das transações e **conciliação** (extrato eletrônico da operadora
  contra as vendas, para todos os clientes de uma vez).

### Projeto separado (como o NotaBig) ou dentro da plataforma?

Recomendação: **módulo isolado dentro da plataforma**. Por quê:

- O NotaBig é separado porque a sped-nfe é PHP. Pagamento é só HTTP, e o NestJS dá conta.
- A plataforma já tem licença, token do ERP e cofre de segredos.
- Um serviço a mais é mais um deploy, mais um log e mais um ponto de falha para quem mantém sozinho.
- Se a plataforma cair, o ERP também não alcança um serviço separado: separar não traz disponibilidade.

Para poder separar depois sem dor:
- tabelas próprias;
- uma rota de entrada só (`/erp/pagamentos/...`);
- ninguém de fora mexendo nas tabelas.

Separar desde já só faria sentido se o "meio de campo" fosse vendido para outros sistemas.

## Perguntas para o debate

1. Vamos de **maquininha inteligente na nuvem** como padrão, ou temos que atender pinpad USB?
2. Para o cliente atual: **trocar o pinpad por Cielo Smart** ou **TEF cobrado à parte**?
3. TEF entra no plano de R$ 200 ou vira **adicional**?
4. Quais operadoras primeiro? (a Cielo pelo cliente atual; depois, quais os outros clientes usam?)
5. **Módulo na plataforma** (recomendado) ou projeto separado?

## Ainda a confirmar

- Modelo do pinpad do cliente e qual programa de TEF está instalado (CliSiTef, PayGo…).
- Quanto dos R$ 350 é TEF e se o contrato está no nome dele ou da central.
- Quais operadoras têm integração pela nuvem (Stone, Rede, PagBank: não verificado).
- Cielo Conecta: custo, cadastro de software house e por onde passa a autorização.

## Fontes

- Cielo Smart, modelos de integração: https://docs.cielo.com.br/cielo-smart/docs/modelos-de-integracao
- Cielo Smart, fluxo do pedido: https://docs.cielo.com.br/cielo-smart/docs/fluxo-e-status-do-pedido
- Cielo Conecta: https://blog.cielo.com.br/produtos-e-servicos/cielo-conecta
- Preços de TEF (revendas): https://www.ethamex.com.br/tef-software-express-sitef-web-mensalidade-para-1-ponto-de-venda ,
  https://grupoarconect.com.br/tef , https://guarutecnologia.com.br/modulo-tef-paygo/
