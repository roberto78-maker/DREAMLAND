"""
Caderno & Pulso — conexão com o Turso/libSQL e esquema do banco.

Configuração (em ordem de prioridade):
  1. st.secrets  (.streamlit/secrets.toml ou Secrets do Streamlit Cloud)
  2. variáveis de ambiente
  3. fallback local: file:banco_local.db

  TURSO_DATABASE_URL = "https://seu-banco-seu-usuario.turso.io"
  TURSO_AUTH_TOKEN   = "seu_token"
"""
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import libsql_client
import streamlit as st

TZ_SP = ZoneInfo("America/Sao_Paulo")


def agora_sp() -> datetime:
    """Data/hora atual estritamente no fuso America/Sao_Paulo."""
    return datetime.now(TZ_SP)


def get_config(key: str, default: str = "") -> str:
    """Lê de st.secrets; se não houver, de variável de ambiente; senão usa o padrão."""
    try:
        valor = st.secrets.get(key)
    except Exception:
        valor = None
    if not valor:
        valor = os.environ.get(key)
    return str(valor or default).strip().strip("'\"")


# ==========================================
# CONEXÃO
# ==========================================
@st.cache_resource
def get_db_client():
    url = get_config("TURSO_DATABASE_URL", "file:banco_local.db")
    token = get_config("TURSO_AUTH_TOKEN", "")

    # libsql-client utiliza o esquema 'file:' para bancos SQLite locais
    if url.startswith("sqlite:///"):
        url = url.replace("sqlite:///", "file:")
    elif url.startswith("sqlite://"):
        url = url.replace("sqlite://", "file:")

    # libsql:// usa WebSocket, que falha no Streamlit Cloud (WSServerHandshakeError).
    # O Turso aceita HTTPS nativamente.
    if url.startswith("libsql://"):
        url = url.replace("libsql://", "https://")

    if url.startswith("file:"):
        return libsql_client.create_client_sync(url)
    return libsql_client.create_client_sync(url=url, auth_token=token)


def mostrar_erro_conexao(e: Exception) -> None:
    st.error("Falha de conexão com o banco de dados (Turso).")
    st.caption(f"Detalhe: {e}")
    st.markdown(
        "Confira nas Secrets do app (**Manage app › ⋮ › Settings › Secrets**):\n"
        "```toml\n"
        "TURSO_DATABASE_URL = \"https://seu-banco-seu-usuario.turso.io\"\n"
        "TURSO_AUTH_TOKEN = \"seu_token_aqui\"\n"
        "```"
    )


# ==========================================
# ESQUEMA
# ==========================================
_SCHEMA = [
    """
    CREATE TABLE IF NOT EXISTS pulso_ancoras (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        categoria TEXT NOT NULL,
        frase_presente TEXT NOT NULL,
        ativa INTEGER NOT NULL DEFAULT 1,
        criado_em TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS pulso_registros (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ancora_id INTEGER NOT NULL,
        data_registro TEXT NOT NULL,
        sentimento_calma INTEGER NOT NULL CHECK (sentimento_calma BETWEEN 1 AND 5),
        criado_em TEXT NOT NULL,
        FOREIGN KEY (ancora_id) REFERENCES pulso_ancoras(id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS evidencias (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data_evidencia TEXT NOT NULL,
        categoria TEXT NOT NULL,
        descricao TEXT NOT NULL,
        impacto INTEGER NOT NULL CHECK (impacto BETWEEN 1 AND 5),
        criado_em TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS revisoes_noturnas (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        data_revisao TEXT NOT NULL,
        cena_original TEXT NOT NULL,
        cena_revisada_presente TEXT NOT NULL,
        estado_final TEXT,
        criado_em TEXT NOT NULL
    )
    """,
]

_SEED_ANCORAS = [
    ("Financeiro",
     "Administro minha vida financeira com clareza, ordem e lucidez, e todo mês temos sobra em caixa para a nossa família."),
    ("Profissional/Estudos",
     "Tudo o que planejo prospera na Polícia Militar de Cascavel e sigo firme no meu fluxo de Direito e Contábeis."),
    ("Família",
     "Vivo com paz e abundância no ambiente profissional e familiar, com minha esposa e minha filha."),
]


@st.cache_resource
def get_db():
    """Cliente pronto para uso: tabelas criadas e frases iniciais semeadas (se vazio)."""
    client = get_db_client()
    for ddl in _SCHEMA:
        client.execute(ddl)

    total = client.execute("SELECT COUNT(*) FROM pulso_ancoras").rows[0][0]
    if total == 0:
        criado = agora_sp().isoformat(timespec="seconds")
        for categoria, frase in _SEED_ANCORAS:
            client.execute(
                "INSERT INTO pulso_ancoras (categoria, frase_presente, ativa, criado_em) VALUES (?, ?, 1, ?)",
                (categoria, frase, criado),
            )
    return client
