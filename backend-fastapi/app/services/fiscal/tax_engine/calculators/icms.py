# ---------------------------------------------------------------------------
# ARQUIVO: app/services/fiscal/tax_engine/calculators/icms.py
# DESCRIÇÃO: Calculador de ICMS por CST (Regime Normal) e CSOSN (Simples Nacional).
#
# CSTs suportados:  00, 20, 40, 41, 60 — e 10, 70 quando o item tem regra de ST
# CSOSNs suportados: 101, 102, 500 — e 201, 202 idem
#
# O ICMS PRÓPRIO do substituto (10/70, 201/202) é o mesmo do 00/20 e 101/102;
# a retenção da ST é calculada à parte (calculators/icms_st.py).
# ---------------------------------------------------------------------------

from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from ..constants import (
    PRECISAO,
    ROUND_MODE,
    CST_ICMS_TRIBUTADO,
    CST_ICMS_REDUZIDA,
    CST_ICMS_ISENTO,
    CST_ICMS_ST,
    CSOSN_COM_CREDITO,
    CSOSN_SEM_CREDITO,
    CSOSN_ST,
    CST_ICMS_SUBSTITUTO,
    CST_ICMS_SUBSTITUTO_REDUZIDA,
    CSOSN_SUBSTITUTO_COM_CREDITO,
    CSOSN_SUBSTITUTO_SEM_CREDITO,
)
from ..exceptions import CSTNaoSuportadoError
from ..types import ItemEntrada


ZERO = Decimal("0")
CEM = Decimal("100")


@dataclass
class ResultadoICMS:
    """Resultado intermediário do cálculo de ICMS para um item."""
    base_calculo: Decimal
    aliquota: Decimal
    valor: Decimal
    situacao_tributaria: str
    origem: int
    reducao_base: Optional[Decimal] = None
    codigo_beneficio_fiscal: Optional[str] = None
    # CSOSN 101 — crédito do Simples Nacional
    aliquota_credito_simples: Optional[Decimal] = None
    valor_credito_simples: Optional[Decimal] = None


def _assert_substituto_tem_regra_de_st(item: ItemEntrada, situacao: str) -> None:
    """
    CST 10/70 e CSOSN 201/202 prometem um grupo de ST na nota. Sem a regra do
    perfil (`st_mva`) o grupo sairia vazio e a SEFAZ rejeitaria — ou pior,
    aceitaria uma nota que promete retenção que ninguém calculou.
    """
    if item.st_mva is None or item.st_mva <= ZERO:
        raise CSTNaoSuportadoError(
            f"Situação tributária '{situacao}' (substituto tributário) exige "
            f"regra de ST no perfil tributário do produto, e só vale em operação "
            f"interestadual para contribuinte. Use 00/20 (ou 102) para operação "
            f"sem retenção.",
            campo="cst_icms" if item.cst_icms else "csosn",
            item=item.numero_item,
        )


def _base_calculo_padrao(
    item: ItemEntrada,
    valor_frete: Decimal,
    valor_seguro: Decimal,
    valor_outras_despesas: Decimal,
    valor_desconto: Decimal,
) -> Decimal:
    """Base de cálculo padrão: produto + frete + seguro + despesas - desconto."""
    return (
        item.valor_bruto + valor_frete + valor_seguro + valor_outras_despesas - valor_desconto
    ).quantize(PRECISAO, ROUND_MODE)


def calcular_icms(
    item: ItemEntrada,
    valor_frete: Decimal,
    valor_seguro: Decimal,
    valor_outras_despesas: Decimal,
    valor_desconto: Decimal,
    simples_nacional: bool,
) -> ResultadoICMS:
    """
    Calcula ICMS de um item conforme seu CST ou CSOSN.

    Args:
        item: Dados do item com alíquotas já resolvidas.
        valor_frete: Frete rateado para este item.
        valor_seguro: Seguro rateado para este item.
        valor_outras_despesas: Outras despesas rateadas.
        valor_desconto: Desconto total (item + rateio nota).
        simples_nacional: Se a empresa é do Simples Nacional.

    Returns:
        ResultadoICMS com base, alíquota e valor calculados.

    Raises:
        CSTNaoSuportadoError: se CST/CSOSN não está implementado.
    """
    if simples_nacional:
        return _calcular_csosn(item, valor_frete, valor_seguro,
                               valor_outras_despesas, valor_desconto)
    return _calcular_cst(item, valor_frete, valor_seguro,
                         valor_outras_despesas, valor_desconto)


def _calcular_cst(
    item: ItemEntrada,
    vf: Decimal, vs: Decimal, vod: Decimal, vd: Decimal,
) -> ResultadoICMS:
    """Calcula ICMS para regime normal por CST."""
    cst = item.cst_icms
    if not cst:
        raise CSTNaoSuportadoError(
            "CST ICMS não definido para o produto.",
            campo="cst_icms", item=item.numero_item,
        )

    base = _base_calculo_padrao(item, vf, vs, vod, vd)

    if cst in CST_ICMS_SUBSTITUTO | CST_ICMS_SUBSTITUTO_REDUZIDA:
        _assert_substituto_tem_regra_de_st(item, cst)

    # CST 00 — Tributada integralmente (10 = idem, como substituto)
    if cst in CST_ICMS_TRIBUTADO | CST_ICMS_SUBSTITUTO:
        valor = (base * item.aliquota_icms / CEM).quantize(PRECISAO, ROUND_MODE)
        return ResultadoICMS(
            base_calculo=base,
            aliquota=item.aliquota_icms,
            valor=valor,
            situacao_tributaria=cst,
            origem=item.origem_mercadoria,
        )

    # CST 20 — Com redução de base de cálculo (70 = idem, como substituto)
    if cst in CST_ICMS_REDUZIDA | CST_ICMS_SUBSTITUTO_REDUZIDA:
        fator_reducao = (CEM - item.reducao_base_icms) / CEM
        base_reduzida = (base * fator_reducao).quantize(PRECISAO, ROUND_MODE)
        valor = (base_reduzida * item.aliquota_icms / CEM).quantize(PRECISAO, ROUND_MODE)
        return ResultadoICMS(
            base_calculo=base_reduzida,
            aliquota=item.aliquota_icms,
            valor=valor,
            situacao_tributaria=cst,
            origem=item.origem_mercadoria,
            reducao_base=item.reducao_base_icms,
            codigo_beneficio_fiscal=item.codigo_beneficio_fiscal,
        )

    # CST 40/41 — Isenta / Não tributada
    if cst in CST_ICMS_ISENTO:
        return ResultadoICMS(
            base_calculo=ZERO,
            aliquota=ZERO,
            valor=ZERO,
            situacao_tributaria=cst,
            origem=item.origem_mercadoria,
        )

    # CST 60 — ICMS cobrado anteriormente por Substituição Tributária
    if cst in CST_ICMS_ST:
        return ResultadoICMS(
            base_calculo=ZERO,
            aliquota=ZERO,
            valor=ZERO,
            situacao_tributaria=cst,
            origem=item.origem_mercadoria,
        )

    raise CSTNaoSuportadoError(
        f"CST ICMS '{cst}' não é suportado nesta versão do motor fiscal. "
        f"CSTs suportados: 00, 10, 20, 40, 41, 60, 70.",
        campo="cst_icms",
        item=item.numero_item,
    )


def _calcular_csosn(
    item: ItemEntrada,
    vf: Decimal, vs: Decimal, vod: Decimal, vd: Decimal,
) -> ResultadoICMS:
    """Calcula ICMS para Simples Nacional por CSOSN."""
    csosn = item.csosn
    if not csosn:
        raise CSTNaoSuportadoError(
            "CSOSN não definido para o produto.",
            campo="csosn", item=item.numero_item,
        )

    base = _base_calculo_padrao(item, vf, vs, vod, vd)

    if csosn in CSOSN_SUBSTITUTO_COM_CREDITO | CSOSN_SUBSTITUTO_SEM_CREDITO:
        _assert_substituto_tem_regra_de_st(item, csosn)

    # CSOSN 101 — Tributada com permissão de crédito (201 = idem, com ST)
    if csosn in CSOSN_COM_CREDITO | CSOSN_SUBSTITUTO_COM_CREDITO:
        # pCredSN é a faixa do Simples, NÃO a alíquota do ICMS (que deu crédito
        # de 18%). O resolver já decidiu; sem ela, não há crédito a calcular.
        aliquota_credito = item.aliquota_credito_simples
        if aliquota_credito is None or aliquota_credito <= ZERO:
            raise CSTNaoSuportadoError(
                f"CSOSN {csosn} sem alíquota de crédito do Simples (pCredSN). "
                f"Informe a do contador em Configurações › Emissão Estadual.",
                campo="aliquota_credito_simples",
                item=item.numero_item,
            )
        valor_credito = (base * aliquota_credito / CEM).quantize(PRECISAO, ROUND_MODE)
        return ResultadoICMS(
            # O grupo ICMSSN101 do XML admite apenas pCredSN e vCredICMSSN —
            # não existe vBC nele. Devolver a base aqui a faria entrar no vBC
            # do cabeçalho pelo consolidador, destacando base de ICMS numa nota
            # do Simples Nacional. O crédito viaja em valor_credito_simples.
            base_calculo=ZERO,
            aliquota=ZERO,
            valor=ZERO,
            situacao_tributaria=csosn,
            origem=item.origem_mercadoria,
            aliquota_credito_simples=aliquota_credito,
            valor_credito_simples=valor_credito,
        )

    # CSOSN 102 — Tributada sem permissão de crédito (202 = idem, com ST)
    if csosn in CSOSN_SEM_CREDITO | CSOSN_SUBSTITUTO_SEM_CREDITO:
        return ResultadoICMS(
            base_calculo=ZERO,
            aliquota=ZERO,
            valor=ZERO,
            situacao_tributaria=csosn,
            origem=item.origem_mercadoria,
        )

    # CSOSN 500 — ICMS cobrado anteriormente por ST
    if csosn in CSOSN_ST:
        return ResultadoICMS(
            base_calculo=ZERO,
            aliquota=ZERO,
            valor=ZERO,
            situacao_tributaria=csosn,
            origem=item.origem_mercadoria,
        )

    raise CSTNaoSuportadoError(
        f"CSOSN '{csosn}' não é suportado nesta versão do motor fiscal. "
        f"CSOSNs suportados: 101, 102, 201, 202, 500.",
        campo="csosn",
        item=item.numero_item,
    )
