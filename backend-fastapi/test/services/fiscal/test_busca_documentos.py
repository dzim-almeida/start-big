# ---------------------------------------------------------------------------
# ARQUIVO: test/services/fiscal/test_busca_documentos.py
# DESCRICAO: Busca da listagem de notas (NF-e/NFC-e/NFS-e). Ate 12/2026 so
#            olhava chave e OS: procurar pelo nome do cliente nao achava nada.
# ---------------------------------------------------------------------------

import pytest
import app.db.session  # noqa: F401  registra as funcoes de busca no SQLite
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.models.cliente import ClientePF, ClientePJ
from app.db.models.documento_fiscal import DocumentoFiscal
from app.db.models.empresa import Empresa
from app.db.models.funcionario import Funcionario
from app.db.models.venda import Venda
from app.services.fiscal.documentos.consultas import listar_documentos


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    sessao = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    yield sessao
    sessao.close()


def _doc(db, ref, **campos):
    doc = DocumentoFiscal(
        tipo_documento="NFE", origem_tipo="VENDA", serie=1, status="AUTORIZADA",
        ref_api=ref, valor_total=1000, ambiente_emissao=2, **campos,
    )
    db.add(doc)
    db.flush()
    return doc


@pytest.fixture
def notas(db):
    db.add(Empresa(id=1, razao_social="Loja Teste LTDA", documento="11222333000181", is_cnpj=True))
    db.flush()
    db.add(Funcionario(id=1, empresa_id=1, nome="Vendedor"))
    db.add(ClientePF(id=1, nome="João Araújo", cpf="12345678909"))
    db.add(ClientePJ(id=2, razao_social="Móveis Planejados LTDA", nome_fantasia="Casa Bela", cnpj="11222333000181"))
    db.flush()
    db.add(Venda(id=10, numero_venda=7, cliente_id=1, funcionario_id=1, subtotal=1000, total=1000, entrega=0, acrescimo=0))
    db.add(Venda(id=11, numero_venda=8, cliente_id=2, funcionario_id=1, subtotal=1000, total=1000, entrega=0, acrescimo=0))
    db.flush()
    # Nota nova: o nome foi gravado na emissão.
    _doc(db, "nova", origem_id=99, numero_documento=150, chave_acesso="3526" + "1" * 40,
         destinatario_nome_enviado="Maria Silva", destinatario_documento_enviado="98765432100")
    # Notas antigas (antes de 11/09/2026): sem snapshot, o nome vem da venda.
    _doc(db, "antiga-pf", origem_id=7, numero_documento=151)
    _doc(db, "antiga-pj", origem_id=8, numero_documento=152)
    db.commit()


def _refs(db, busca):
    return {d.ref_api for d in listar_documentos(db, busca=busca).items}


def test_acha_pelo_nome_gravado_na_nota(db, notas):
    assert _refs(db, "maria") == {"nova"}


def test_acha_nota_antiga_pelo_cliente_da_venda_sem_acento(db, notas):
    assert _refs(db, "joao araujo") == {"antiga-pf"}


def test_acha_pj_pela_razao_social_ou_fantasia(db, notas):
    assert _refs(db, "moveis") == {"antiga-pj"}
    assert _refs(db, "casa bela") == {"antiga-pj"}


def test_acha_pelo_cpf_com_pontuacao(db, notas):
    assert _refs(db, "123.456.789-09") == {"antiga-pf"}
    assert _refs(db, "987.654.321-00") == {"nova"}


def test_acha_pelo_numero_da_nota_e_pela_chave(db, notas):
    assert _refs(db, "151") == {"antiga-pf"}
    assert _refs(db, "1" * 20) == {"nova"}


def test_nome_que_nao_existe_nao_traz_nada(db, notas):
    assert _refs(db, "Fulano") == set()


def test_busca_vazia_traz_tudo(db, notas):
    assert _refs(db, "   ") == {"nova", "antiga-pf", "antiga-pj"}
