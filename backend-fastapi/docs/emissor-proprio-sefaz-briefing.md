# Emissor fiscal próprio (sair da Focus) — briefing para o projeto web

> Escrito em 28/11/2026 a partir do lado do **ERP**, para abrir a conversa no
> projeto da **plataforma web** (NestJS, api.startbig.com.br). Nada aqui foi
> decidido nem implementado: é ponto de partida para debate. O que está marcado
> como **[verificar na web]** só o código da plataforma responde.

## 1. O problema

Hoje a plataforma repassa as notas para a **Focus NFe** e cobra do cliente uma
franquia de **70 notas/mês** e **R$ 1 por nota acima disso**. Um cliente com 300
notas/mês paga R$ 230 a mais sobre um plano de R$ 180. Isso pune justamente o
cliente que mais usa (e mais vende), inviabiliza varejo com NFC-e (balcão
movimentado passa de 1.000 cupons/mês) e torna a fatura imprevisível.

A conclusão foi: **o problema não é o preço por nota, é depender de um emissor
pago por volume.** Com emissor próprio o custo marginal da nota vira ~zero
(servidor), e "notas ilimitadas no plano" passa a ser argumento de venda.

## 2. O que já está a favor

O ERP **não conhece a Focus**: ele fala só com a plataforma
(`backend-fastapi/app/services/fiscal/http/client_startbig.py`). A troca de
emissor acontece **inteira dentro da web**, sem instalador novo nos clientes.

Rotas que o ERP chama hoje (todas com `Authorization: Bearer <token da licença>`):

| Rota | Uso |
|---|---|
| `POST /erp/fiscal/nfe/emitir` · `/nfce/emitir` · `/nfse/emitir` | Corpo `{ref, payload}`; cabeçalhos `X-Idempotency-Key` e `X-Confirmar-Duplicidade: sim` |
| `/erp/fiscal/{nfe\|nfce\|nfse}/consultar` · `/cancelar` · `/inutilizar` | Famílias separadas por modelo (módulo e cota próprios) |
| `POST /erp/fiscal/nfe/carta-correcao` | CC-e |
| `POST /erp/fiscal/certificado` · `/csc` · `/ativacao` | Envio do A1, CSC da NFC-e, ativação em um passo |
| `GET /erp/fiscal/franquia` · `/config` · `/nfse/municipio` · `/nfse/habilitacao` | Saldo, configuração, rota municipal |
| download de XML/PDF | caminhos devolvidos na resposta da emissão |

### ⚠️ O contrato é o "dialeto Focus"

Isto é o ponto mais importante do briefing:

- **O `payload` que o ERP manda já está no formato JSON da Focus**
  (`natureza_operacao`, `presenca_comprador`, `formas_pagamento`,
  `icms_situacao_tributaria`… — ver `app/services/fiscal/payload/builder.py`).
  Logo, o emissor próprio precisa aceitar **o JSON da Focus como entrada** e
  convertê-lo em XML 4.00. Esse mapeamento é o miolo do trabalho.
- **A resposta** é lida aceitando os nomes da Focus *ou* os normalizados
  (`status_focus`, `numero_protocolo`/`protocolo`, `caminho_danfe`/`url_pdf`,
  `caminho_xml_nota_fiscal`/`url_xml`, `qrcode_url`/`qrcode`, `status_sefaz`/
  `codigo_sefaz`, `mensagem_sefaz`, `codigo`). O emissor próprio deve devolver
  **o mesmo formato** — de preferência o normalizado, mantendo `status_focus`
  com os mesmos valores (`autorizado`, `denegado`, `erro_autorizacao`…), porque o
  ERP separa denegada de rejeitada por ele.
- **Semântica de erro que o ERP depende** (não pode mudar):
  - **4xx sem `codigo_sefaz`** = nada foi transmitido (não queima número, não é
    rejeição);
  - **5xx, timeout ou queda de conexão** = emissão **incerta** (pode estar
    autorizada) → o ERP consulta depois. O emissor próprio precisa ser
    **idempotente por `ref`** para essa consulta achar a nota;
  - recusas da plataforma com `{codigo, mensagem}`: `FRANQUIA_ESGOTADA`,
    `TETO_MENSAL_ATINGIDO` (402), `NOTA_DUPLICADA_SUSPEITA` (409).

### Coisas que a Focus faz "escondida" e que viram nossas

- **Valor aproximado dos tributos (Lei da Transparência / IBPT):** a Focus calcula
  o `vTotTrib` por NCM e só o devolve no XML (o ERP lê de lá em
  `payload/tributos_xml.py`). Emissor próprio precisa da **tabela IBPT** e do
  cálculo.
- **DANFE (PDF) e DANFCE** com QR Code; armazenamento dos XMLs (5 anos).
- **Numeração/série** **[verificar na web]**: quem controla hoje — o ERP manda o
  número ou a Focus atribui?
- **Responsável técnico (`infRespTec`)**: hoje provavelmente sai o CNPJ da Focus
  **[verificar no XML de uma nota emitida]**. Passa a ser o da StartBig.
- **NFS-e municipal**: milhares de padrões — é onde a Focus realmente vale.

## 3. A proposta em debate

**Um segundo backend, em Python, só para falar com a SEFAZ**, numa rede interna.
O Nest continua sendo a única porta de entrada do ERP.

```
ERP ──JSON Focus──► Nest (porta de entrada)                Python (emissor, rede interna)
                    • auth, licença, módulo                 • JSON Focus → XML 4.00 (nfelib)
                    • franquia / nota duplicada / idempot.  • assina com A1 do cliente
                    • contrato igual ao de hoje      ──►    • SOAP + mTLS p/ SEFAZ da UF
                    • escolhe Focus ou Próprio por CNPJ     • eventos (cancel., CC-e, inut.)
                    • histórico das notas            ◄──    • DANFE/DANFCE, IBPT
                                                            • devolve protocolo, XML, PDF
```

No Nest: interface `EmissorFiscal` com `EmissorFocus` (código atual) e
`EmissorProprio` (cliente HTTP do serviço Python), escolhida **por CNPJ** com uma
chave liga/desliga. Rotas e contrato não mudam.

**Por que serviço separado:** ciclo de atualização próprio (Notas Técnicas mudam
várias vezes por ano, e a Reforma Tributária IBS/CBS vai mudar o layout até
2033); falha no emissor não derruba login/licenças; certificados isolados num
serviço sem exposição na internet; homologa-se sozinho.

**Por que Python:** o Alan já domina (backend do ERP é FastAPI); bibliotecas mais
testadas que as de Node — `nfelib` (classes geradas dos XSD, usada em produção
pela OCA/Odoo Brasil) + `erpbrasil.edoc` (assinatura e transmissão), ou `PyNFe`
(mais simples, tem NFC-e com QR Code). O motor fiscal do ERP já é Python.

**Alternativa descartada por ora:** tudo dentro do Nest com `nfewizard-io` (Node).
Viável, mas ecossistema mais novo e assinatura XML em Node é onde mais se apanha.
Fica como plano B. O SDK da NFE.io **não** serve — é outro fornecedor pago.

**Custo da escolha:** mais um serviço para implantar/monitorar, autenticação
interna Nest↔Python (token de serviço), logs em dois lugares (usar o mesmo `ref`
nos dois).

## 4. Escopo por documento

| Documento | Decisão sugerida |
|---|---|
| **NF-e (55)** | Próprio — começa por ela (menos volume, mais simples) |
| **NFC-e (65)** | Próprio — maior economia; contingência offline (tpEmis 9) só depois da NF-e firme |
| **NFS-e Nacional (DPS/ADN)** | Próprio numa 2ª etapa |
| **NFS-e municipal** | **Continua na Focus**, só para quem precisar |

## 5. Lado legal / cadastros

- **SEFAZ não cobra** pelo cadastro de software house (confirmar em cada portal).
  Custo real: e-CNPJ da StartBig (o Alan já tem A1), tempo dele e do contador.
- **Ceará exige credenciamento da software house para NFC-e** (o Junior está lá).
  Pedir **em paralelo** ao desenvolvimento — não depende de código. O CE trocou
  MF-e/CF-e pela NFC-e (CF-e só até 31/12/2025).
- **Paraná exige CSRT** (só NF-e 55). AM, MS, PE, SC, TO validam o CNPJ do
  responsável técnico sem CSRT. Demais: só preencher `infRespTec`.
- **CNPJ da StartBig é MEI** (titular: Alan). Dois pontos para o contador:
  (1) MEI não tem CNAE de software (6201-5/01 / 6202-3/00) entre as permitidas;
  (2) teto de R$ 81 mil/ano ≈ 37 clientes a R$ 180. **Desenquadrar para ME mantém
  o mesmo CNPJ**, então os credenciamentos não se perdem. Fazer isso **antes** do
  primeiro credenciamento de produção. Homologação pode usar o A1 do MEI já.

## 6. Migração sem risco (fases)

0. **Teste curto (1–2 dias)**: FastAPI mínimo + `nfelib`/`erpbrasil.edoc` (ou
   `PyNFe`), A1 do Alan, **homologação**: emitir NF-e, consultar, cancelar;
   emitir NFC-e com QR Code. Pegar **um JSON real** que o ERP mandou (o ERP
   registra o payload em `_registrar_payload`) e medir o custo do mapeamento.
1. **Adaptador no Nest** (`EmissorFiscal`, escolha por CNPJ), Focus como padrão.
2. **Homologação completa** na empresa do Alan: emitir, consultar, cancelar,
   CC-e, inutilizar — respostas batendo com as da Focus campo a campo.
3. **Canário em produção**: um cliente, uma UF, Focus de reserva (volta a chave).
4. **Expandir por UF** (cada UF autorizadora testada à parte).
5. **NFC-e** (com contingência offline) → **NFS-e Nacional** → reprecificar planos.

## 7. Perguntas para responder no projeto web

1. Onde a plataforma chama a Focus hoje (módulo, serviço, quantos pontos)? Já
   existe alguma abstração ou é chamada direta?
2. O `payload` do ERP é repassado **cru** para a Focus ou a plataforma
   transforma/complementa algo (emitente, endereço, CSC, série, número)?
3. Como e onde os **A1 e senhas** ficam guardados (o `FISCAL_TOKENS_KEY` cifra o
   quê)? A plataforma consegue **assinar** com eles, ou a cópia utilizável só
   está na Focus?
4. Quem atribui **número e série**? Como a idempotência por `ref`/
   `X-Idempotency-Key` está implementada?
5. Onde ficam XML e PDF (S3?) e como os caminhos são servidos ao ERP?
6. Como a **franquia** é contada (por modelo? por CNPJ?) — ela continua valendo
   como proteção, só muda o número por plano.
7. Hospedagem/deploy: containers? Dá para subir um serviço Python interno ao lado?
8. Em quais **UFs** estão os clientes que emitem hoje, e quanto cada um emite por
   mês (NF-e × NFC-e × NFS-e)? Isso define a ordem dos credenciamentos e o
   tamanho das faixas de plano.
9. Quanto se paga hoje à Focus (por CNPJ, cota incluída, excedente)? Para
   comparar com o custo de manter o emissor.

## 8. Respostas do projeto web (28/11/2026) e o que elas mudam

| # | Resposta da web | Consequência |
|---|---|---|
| 1 | Sem interface: `FocusNfeService` chamado direto em emissão, NFS-e, ativação, saúde fiscal e municípios. `mapResultado` já normaliza. | Primeiro passo é extrair a interface `EmissorFiscal` em volta do `FocusNfeService` — refatoração sem mudança de comportamento, dá para fazer já. `mapResultado` é a costura. |
| 2 | Payload traduzido de aninhado para plano; confere CNPJ do emitente × licença. | O emissor Python recebe o **formato plano** (o que vai à Focus), não o do ERP. |
| 3 | **A1 e CSC só na Focus.** Plataforma não assina nada. | Bloqueio nº 1. Mas o **ERP guarda o .pfx localmente** (`certificado_digital_path`) e a senha cifrada com Fernet (`empresa_fiscal_settings.py`) — o `POST /erp/fiscal/certificado` pode passar a **guardar uma cópia cifrada na plataforma** além de repassar à Focus. Fazer isso cedo torna a migração invisível para o cliente. |
| 4 | Numeração não está na plataforma. | **Confirmado no ERP:** quem numera é o ERP (`ultimo_numero_nfe`/`nfce` em `empresa_fiscal_settings`, regras em `services/fiscal/emissoes/numeracao.py`, inclusive 539). O emissor só usa o número do payload. Idempotência: tabela `idempotenciaFiscal` + consulta por `ref` na Focus → no próprio, consulta por `ref` no banco do emissor. |
| 5 | XML/PDF ficam **na Focus**, sem S3. | Precisa de armazenamento próprio (5 anos). E **antes de sair da Focus, baixar o histórico** de cada CNPJ (ou confirmar que o ERP já guarda cópia local de cada XML). |
| 6 | Cota por modelo (`FiscalCotaService`) + franquia somada (`FiscalFranquiaService`). | Continuam no Nest, independentes do emissor. |
| 7 | pm2 na VPS, sem containers. Python em `127.0.0.1` dá. | Serviço Python sob o mesmo pm2, só loopback → sem exposição e sem token complexo. |
| 8–9 | `scripts/censo-fiscal.ts` em produção; fatura da Focus. | Rodar o censo e pegar a fatura **antes** de decidir o tamanho do projeto. |

**Riscos levantados pela web (concordo com os três):**
- **Manutenção contínua > construção** (NTs, IBS/CBS, SEFAZ fora, SVC-AN/SVC-RS,
  NF-e assíncrona em alguns estados), com um dev só.
- **NFC-e offline:** centralizado na web, loja sem internet não emite — igual
  hoje com a Focus. Contingência de verdade exige assinar **na loja**. Ponto a
  favor do Python: o backend do ERP já é Python e já tem o A1 local, então a
  mesma biblioteca do emissor poderia rodar no sidecar só para contingência.
- **Fazer as contas:** negociar preço por volume na Focus + planos por faixa
  resolve o comercial em semanas; o emissor próprio leva meses. **Os dois não se
  excluem:** a primeira é a ponte, a segunda o destino.

### Decisão do Alan (28/11/2026): **não negociar com a Focus — ir para o emissor próprio**

A Focus custa ~**R$ 500/mês** e o volume total é de no máximo **~1.000 notas/mês
em dois clientes**: a conta não fecha, é prejuízo, e não há volume para negociar.
A "ponte" está descartada. Consequências:

- **Escopo pequeno de propósito:** só as UFs e os modelos que esses dois clientes
  usam. Nada de "todas as UFs" na primeira versão.
- **A meta é desligar a Focus inteira.** Isso só é possível se ninguém depender de
  NFS-e **municipal** — conferir antes (a rota municipal da G6 tem cliente?).
- **Volume baixo é vantagem:** canário com dois clientes é controlável, e a
  contingência SVC pode vir depois sem drama.
- A Focus fica ligada **até** o último cliente virar a chave; depois, cancelar o
  plano e baixar o histórico de XML.

**Atualização (28/11):** hoje **só um cliente emite** — loja de roupa em **São
Paulo**. Escopo da v1 = **uma UF (SP, autorizadora própria: SEFAZ-SP)** e o modelo
que essa loja usa (**confirmar: NF-e 55 ou NFC-e 65**). O ERP guarda localmente
também o **CSC** (`csc_id`/`csc_token` em `empresa_fiscal_settings`), então NFC-e
não depende de recuperar nada da Focus. CE (Junior) e demais UFs entram só quando
um cliente de lá começar a emitir.

## Fontes consultadas (do lado do ERP)

- Credenciamento de software house — Tecnospeed: https://blog.tecnospeed.com.br/credenciamento-de-software-house-na-sefaz-dos-estados/
- NFC-e no Ceará — Tecnospeed: https://blog.tecnospeed.com.br/como-emitir-nfc-e-no-ceara/
- Descontinuidade do MF-e (CE) — Alterdata: https://ajuda.alterdata.com.br/x/7owmE
- Responsável técnico / CSRT 2026 — nfe.io: https://nfe.io/docs/release-notes/2026-9-responsavel-tecnico-infresptec/
- NFeWizard (Node): https://www.tabnews.com.br/Maurelima/2-anos-da-minha-primeira-lib-open-source-como-a-nfewizard-evoluiu-60-mil-downloads
- sped-nfe (PHP): https://packagist.org/packages/nfephp-org/sped-nfe
