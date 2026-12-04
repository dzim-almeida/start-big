# ---------------------------------------------------------------------------
# ARQUIVO: services/fiscal/payload/totais.py (era services/fiscal/payload_totais.py ate 13/10/2026)
# DESCRIÇÃO: Totais da nota e formas de pagamento (com o fechamento conferido).
#
# Saiu do payload_builder.py na F5 (07/10/2026), sem mudar comportamento: o
# código foi movido, não reescrito. O payload da nota não muda nem um byte
# (test_payload_fotografias.py).
# ---------------------------------------------------------------------------

from typing import Optional
from app.db.models.venda import Venda
from app.services.fiscal.tax_engine.types import ResultadoCalculo
from app.services.fiscal.payload.comum import _centavos_para_reais


def _totais_interestaduais(t) -> dict:
    """vBCST/vST e vICMSUFDest/vFCPUFDest do cabeçalho — só quando existem."""
    campos = {}
    if t.valor_icms_st and t.valor_icms_st > 0:
        campos["icms_base_calculo_st"] = float(t.base_calculo_icms_st)
        campos["icms_valor_total_st"] = float(t.valor_icms_st)
    if t.valor_difal and t.valor_difal > 0:
        campos["icms_valor_total_uf_destino"] = float(t.valor_difal)    # vICMSUFDest
    if t.valor_fcp and t.valor_fcp > 0:
        campos["fcp_valor_total_uf_destino"] = float(t.valor_fcp)       # vFCPUFDest
    return campos


# Códigos SEFAZ que levam o grupo `card` (tpIntegra). Fora deles é ruído no
# XML — dizer "não integrado" num pagamento em dinheiro não descreve nada.
_CODIGOS_SEFAZ_CARTAO = {"03", "04"}  # 03 crédito, 04 débito

# PIX (17) leva o grupo SÓ na NFC-e: lá a SEFAZ o exige (NT 2025.001, regra
# 391) e recusava o cupom pago com PIX. Na NF-e ele é opcional e a nota com
# PIX já sai autorizada sem ele — não mexer. No PIX por QR da maquininha ou do
# app do banco o certo é 2 (não integrado), que é o padrão daqui.
_CODIGOS_SEFAZ_CARTAO_NFCE = _CODIGOS_SEFAZ_CARTAO | {"17"}
MODELO_NFCE = 65


# tpIntegra da SEFAZ: 1 = integrado ao sistema (TEF), 2 = não integrado (POS).
_TP_INTEGRA = {"TEF": 1, "POS": 2}


def _montar_pagamentos(venda: Venda, modelo: int = 55) -> list[dict]:
    pagamentos = []
    com_grupo_cartao = _CODIGOS_SEFAZ_CARTAO_NFCE if modelo == MODELO_NFCE else _CODIGOS_SEFAZ_CARTAO

    for pag in venda.pagamentos:
        forma = pag.forma_pagamento
        codigo = forma.codigo_sefaz or "99"
        pag_dict = {
            "forma_pagamento": codigo,
            "valor_pagamento": _centavos_para_reais(pag.valor),  # já retorna float
        }

        if codigo in com_grupo_cartao:
            # Sem classificação cadastrada, assume POS (não integrado). É o
            # arranjo da maioria das lojas pequenas, e afirmar integração que
            # não existe descreveria mal a operação num documento fiscal.
            integracao = getattr(forma, "tipo_integracao", None) or "POS"
            if integracao != "NAO_SE_APLICA":
                pag_dict["tipo_integracao"] = _TP_INTEGRA.get(integracao, 2)

        pagamentos.append(pag_dict)

    return pagamentos


def _validar_fechamento_pagamentos(
    pagamentos: list[dict], valor_troco: float, valor_total_nota: float
) -> None:
    """
    Confere a regra do grupo <pag>: soma dos pagamentos − troco == total da nota.

    A SEFAZ audita isso (Rejeição 767). Falhar aqui é barato; descobrir na
    transmissão custa o número da nota e uma inutilização.
    """
    soma_pagamentos = round(sum(p["valor_pagamento"] for p in pagamentos), 2)
    liquido = round(soma_pagamentos - valor_troco, 2)

    if liquido != round(valor_total_nota, 2):
        raise ValueError(
            f"Pagamentos não fecham com o total da nota: "
            f"soma dos pagamentos R$ {soma_pagamentos:.2f} − troco R$ {valor_troco:.2f} "
            f"= R$ {liquido:.2f}, mas o total da nota é R$ {valor_total_nota:.2f}."
        )


def _montar_totais_pagamentos(
    venda: Venda, resultado_calculo: Optional[ResultadoCalculo], modelo: int = 55,
) -> tuple[dict, list[dict], float]:
    """Totais, formas de pagamento e troco — comuns a NF-e e NFC-e.

    Já deixa a equação de fechamento conferida: a SEFAZ audita
    `Σ pagamentos − troco == total` nos dois modelos (Rejeição 767), e na NFC-e
    o troco em dinheiro é a regra, não a exceção.
    """
    if resultado_calculo:
        t = resultado_calculo.totais
        totais = {
            "valor_produtos": float(t.valor_total_produtos),
            "valor_frete": float(t.valor_frete),
            "valor_seguro": float(t.valor_seguro),
            "valor_outras_despesas": float(t.valor_outras_despesas),
            "valor_desconto": float(t.valor_desconto),
            "icms_base_calculo": float(t.base_calculo_icms),
            "icms_valor_total": float(t.valor_icms),
            "valor_total": float(t.valor_total_nota),   # já inclui a ST (não o DIFAL)
            **_totais_interestaduais(t),
        }
    else:
        totais = {
            "valor_produtos": _centavos_para_reais(venda.total),
            "valor_desconto": 0.0,
            "valor_frete": 0.0,
            "valor_seguro": 0.0,
            "valor_outras_despesas": 0.0,
            "icms_base_calculo": 0.0,
            "icms_valor_total": 0.0,
            "valor_total": _centavos_para_reais(venda.total),
        }

    # Remessa da entrega futura (marcenaria, F4): o pagamento foi na nota de
    # simples faturamento; esta leva "90 - sem pagamento", valor zero.
    if getattr(venda, "sem_pagamento", False):
        return totais, [{"forma_pagamento": "90", "valor_pagamento": 0.0}], 0.0

    formas_pagamento = _montar_pagamentos(venda, modelo)
    valor_troco = _centavos_para_reais(venda.troco or 0)

    _validar_fechamento_pagamentos(formas_pagamento, valor_troco, totais["valor_total"])

    return totais, formas_pagamento, valor_troco
