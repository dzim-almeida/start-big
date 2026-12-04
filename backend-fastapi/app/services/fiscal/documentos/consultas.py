# ---------------------------------------------------------------------------
# ARQUIVO: services/fiscal/documentos/consultas.py (era services/fiscal/documento.py ate 13/10/2026)
# DESCRIÇÃO: CRUD e consultas para documentos fiscais do Centro Fiscal.
# ---------------------------------------------------------------------------

from typing import Optional, List
from fastapi import HTTPException, status
from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import Session, with_polymorphic
from app.core.busca import filtro_busca
from app.db.crud.cliente.consultas import _campos_busca as _campos_busca_cliente

from app.db.models.documento_fiscal import DocumentoFiscal
from app.db.models.venda import Venda
from app.db.models.cliente import Cliente, ClientePF, ClientePJ
from app.db.crud import fiscal as fiscal_crud
from app.services.fiscal.cadastro.tributacao import fiscal_efetivo
from app.schemas.precificacao.quantidade import normalizar_quantidade
from app.schemas.fiscal.documento import (
    DocumentoFiscalHistorico,
    DocumentoFiscalListRead,
    DocumentoFiscalRead,
    DocumentoFiscalResumo,
    DocumentoItemResumo,
)


def _itens_do_snapshot(doc: DocumentoFiscal) -> list[DocumentoItemResumo]:
    """Itens como foram ENVIADOS à SEFAZ, lidos do snapshot da emissão."""
    return [
        DocumentoItemResumo(
            id=item.id,
            produto_id=item.produto_id,
            nome=item.descricao,
            codigo_barras=item.codigo_barras,
            # O snapshot guarda a quantidade em milésimos. Até 07/10/2026 a tela
            # arredondava para inteiro — e uma nota de 3,5 kg aparecia com 4.
            quantidade=normalizar_quantidade(item.quantidade_milesimos / 1000),
            valor_unitario=item.valor_unitario,
            subtotal=item.valor_bruto,
            desconto=item.valor_desconto,
            ncm=item.ncm,
            cfop=item.cfop,
            quantidade_milesimos=item.quantidade_milesimos,
            quantidade_devolvida_acumulada=item.quantidade_devolvida_acumulada or 0,
        )
        for item in doc.itens
    ]


def _hidratar_documento_com_venda(db: Session, doc: DocumentoFiscal) -> DocumentoFiscalRead:
    """Hidrata DocumentoFiscalRead com dados enriquecidos de venda, cliente e itens."""
    doc_read = DocumentoFiscalRead.model_validate(doc)

    # O arquivo está mesmo no disco? Não basta a coluna estar preenchida: o
    # cliente pode ter restaurado um backup antigo, ou apagado a pasta. A tela
    # promete "funciona sem internet" — a promessa é conferida aqui.
    import os
    doc_read.xml_local = bool(
        doc.caminho_xml_local and os.path.exists(doc.caminho_xml_local)
    )
    doc_read.pdf_local = bool(
        doc.caminho_pdf_local and os.path.exists(doc.caminho_pdf_local)
    )

    # Só as AUTORIZADAS contam: rejeitada não existe na SEFAZ. A relação já
    # vem ordenada por sequência, então a última da lista é a vigente.
    cartas_vigentes = [c for c in doc.cartas_correcao if c.status == "AUTORIZADA"]
    doc_read.total_cartas_correcao = len(cartas_vigentes)
    doc_read.ultima_carta_correcao = cartas_vigentes[-1].correcao if cartas_vigentes else None

    # O snapshot manda quando existe.
    #
    # Sem ele, os itens eram reconstruídos AO VIVO de `item.produto.fiscal` —
    # então trocar o NCM de um produto mudava o que uma nota já autorizada
    # exibia, e o lojista via um documento diferente do XML que está na SEFAZ.
    # A reconstrução continua abaixo, só como fallback para documentos
    # anteriores a 05/09/2026.
    if doc.itens:
        doc_read.itens_resumo = _itens_do_snapshot(doc)
        doc_read.totalmente_devolvida = all(
            (item.quantidade_devolvida_acumulada or 0) >= item.quantidade_milesimos
            for item in doc.itens
        )

    if doc.origem_tipo == "VENDA" and doc.origem_id is not None:
        venda = (
            db.query(Venda)
            .filter(Venda.numero_venda == doc.origem_id)
            .first()
        )
        if not venda:
            venda = db.query(Venda).filter(Venda.id == doc.origem_id).first()

        if venda:
            doc_read.venda_id = venda.id
            if venda.cliente_id:
                doc_read.destinatario_id = venda.cliente_id
                cliente = db.query(Cliente).filter(Cliente.id == venda.cliente_id).first()
                if cliente:
                    if cliente.tipo and cliente.tipo.value == "PF":
                        pf = db.query(ClientePF).filter(ClientePF.id == cliente.id).first()
                        if pf:
                            doc_read.destinatario_nome = pf.nome
                            doc_read.destinatario_documento = pf.cpf
                    elif cliente.tipo and cliente.tipo.value == "PJ":
                        pj = db.query(ClientePJ).filter(ClientePJ.id == cliente.id).first()
                        if pj:
                            doc_read.destinatario_nome = pj.razao_social or pj.nome_fantasia
                            doc_read.destinatario_documento = pj.cnpj

                    end = cliente.endereco[0] if isinstance(cliente.endereco, list) and cliente.endereco else (cliente.endereco if hasattr(cliente.endereco, "estado") else None)
                    if end:
                        doc_read.destinatario_uf = (
                            end.estado.value
                            if hasattr(end.estado, "value")
                            else str(end.estado)
                        )
                        doc_read.destinatario_municipio = end.cidade
            else:
                doc_read.destinatario_nome = "Consumidor Final"


            # Itens da venda para conferência fiscal
            itens_list = []
            for item in venda.itens:
                ncm = None
                cfop = None
                cod_barras = None
                nome_prod = item.descricao_avulsa or (item.produto.nome if item.produto else "Item")
                if item.produto:
                    cod_barras = item.produto.codigo_barras
                    # Cascata, não `produto.fiscal` cru: o CFOP pode vir do
                    # padrão da loja, e esta hidratação precisa mostrar o que
                    # de fato foi para a nota. (Só alcança documento sem
                    # snapshot — o snapshot congelado vence, logo abaixo.)
                    fiscal_do_item = fiscal_efetivo(db, item.produto)
                    if fiscal_do_item:
                        ncm = fiscal_do_item.ncm
                        cfop = fiscal_do_item.cfop_padrao

                itens_list.append(
                    DocumentoItemResumo(
                        id=item.id,
                        produto_id=item.produto_id,
                        nome=nome_prod,
                        codigo_barras=cod_barras,
                        quantidade=item.quantidade,
                        valor_unitario=item.valor_unitario,
                        subtotal=item.subtotal,
                        desconto=(item.desconto or 0) + (getattr(item, "desconto_regra", 0) or 0),
                        ncm=ncm,
                        cfop=cfop,
                    )
                )
            # Só sobrescreve se o snapshot não respondeu — ver comentário no topo.
            if not doc.itens:
                doc_read.itens_resumo = itens_list

    # O que FOI ENVIADO vence o cadastro atual: e o que a SEFAZ viu, e o
    # cadastro pode ter sido corrigido depois da recusa. Documentos anteriores
    # a 11/09/2026 nao tem isso e ficam com a hidratacao pela venda.
    if doc.destinatario_documento_enviado:
        doc_read.destinatario_documento = doc.destinatario_documento_enviado
    if doc.destinatario_nome_enviado:
        doc_read.destinatario_nome = doc.destinatario_nome_enviado

    return doc_read


def _filtro_busca_documento(busca: str):
    """
    Busca da listagem: chave, número da nota, OS e DESTINATÁRIO.

    Até 12/2026 só olhava chave e OS, embora o campo prometesse "destinatário":
    procurar a nota pelo nome do cliente não achava nada. O nome vem por dois
    caminhos, os mesmos da hidratação (`_hidratar_documento_com_venda`):

      * `destinatario_*_enviado` — o que foi na nota (documentos desde 11/09/2026);
      * o cliente da venda de origem — documentos anteriores, que não têm o
        snapshot. `origem_id` guarda o número da venda ou, nos antigos, o id.

    Mesmo motor da busca de cliente (`core/busca.py`): ignora acento,
    maiúscula e ordem das palavras, e acha CPF/CNPJ digitado com pontuação.
    """
    campos_do_documento = (
        DocumentoFiscal.chave_acesso,
        DocumentoFiscal.origem_numero_os,
        DocumentoFiscal.destinatario_nome_enviado,
        DocumentoFiscal.destinatario_documento_enviado,
        cast(DocumentoFiscal.numero_documento, String),
    )
    pelo_documento = filtro_busca(busca, campos_do_documento)
    if pelo_documento is None:
        return None

    clientes = with_polymorphic(Cliente, [ClientePF, ClientePJ])
    ids_clientes = select(clientes.id).where(filtro_busca(busca, _campos_busca_cliente(clientes)))
    vendas_do_cliente = Venda.cliente_id.in_(ids_clientes)
    pela_venda = and_(
        DocumentoFiscal.origem_tipo == "VENDA",
        or_(
            DocumentoFiscal.origem_id.in_(select(Venda.numero_venda).where(vendas_do_cliente)),
            DocumentoFiscal.origem_id.in_(select(Venda.id).where(vendas_do_cliente)),
        ),
    )
    return or_(pelo_documento, pela_venda)


def listar_documentos(
    db: Session,
    *,
    status_filtro: Optional[str] = None,
    tipo: Optional[str] = None,
    origem: Optional[str] = None,
    busca: Optional[str] = None,
    data_inicio=None,
    data_fim=None,
    pagina: int = 1,
    por_pagina: int = 20,
) -> DocumentoFiscalListRead:
    query = db.query(DocumentoFiscal)

    if status_filtro:
        query = query.filter(DocumentoFiscal.status == status_filtro.upper())
    if tipo:
        query = query.filter(DocumentoFiscal.tipo_documento == tipo.upper())
    if origem:
        query = query.filter(DocumentoFiscal.origem_tipo == origem.upper())
    if busca:
        filtro = _filtro_busca_documento(busca)
        if filtro is not None:
            query = query.filter(filtro)
    if data_inicio:
        query = query.filter(DocumentoFiscal.data_emissao >= data_inicio)
    if data_fim:
        query = query.filter(DocumentoFiscal.data_emissao <= data_fim)

    total = query.count()
    total_paginas = (total + por_pagina - 1) // por_pagina if total > 0 else 0

    items = (
        query.order_by(DocumentoFiscal.data_criacao.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        .all()
    )

    docs = [_hidratar_documento_com_venda(db, item) for item in items]

    return DocumentoFiscalListRead(
        items=docs,
        total=total,
        pagina=pagina,
        paginas=total_paginas,
    )


def obter_documento(db: Session, documento_id: int) -> DocumentoFiscalRead:
    doc = db.query(DocumentoFiscal).filter(DocumentoFiscal.id == documento_id).first()
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Documento fiscal não encontrado.",
        )
    return _hidratar_documento_com_venda(db, doc)


def obter_resumo(db: Session, tipo: Optional[str] = None) -> DocumentoFiscalResumo:
    """Contadores por status, opcionalmente restritos a um tipo de documento.

    O `tipo` existe para as telas por modelo (NF-e, NFC-e): sem ele a tela da
    NFC-e mostraria também as NF-e nos cartões, e o lojista leria "3 rejeitadas"
    achando que são cupons quando são notas de outro modelo.
    """
    consulta = db.query(DocumentoFiscal.status, func.count(DocumentoFiscal.id))
    if tipo:
        consulta = consulta.filter(DocumentoFiscal.tipo_documento == tipo)

    resultados = consulta.group_by(DocumentoFiscal.status).all()

    contadores = {row[0]: row[1] for row in resultados}

    return DocumentoFiscalResumo(
        pendentes=contadores.get("PENDENTE", 0) + contadores.get("PROCESSANDO", 0),
        autorizadas=contadores.get("AUTORIZADA", 0),
        rejeitadas=contadores.get("REJEITADA", 0),
        canceladas=contadores.get("CANCELADA", 0) + contadores.get("DENEGADA", 0),
    )


def obter_historico_tentativas(db: Session, documento_id: int) -> DocumentoFiscalHistorico:
    """Retorna cadeia completa de tentativas (do mais recente ao mais antigo) hidratada."""
    from app.services.fiscal.emissao import obter_historico_tentativas as _historico

    tentativas_models = _historico(db, documento_id)
    tentativas = [_hidratar_documento_com_venda(db, t) for t in tentativas_models]

    return DocumentoFiscalHistorico(
        tentativas=tentativas,
        total_tentativas=len(tentativas),
    )
