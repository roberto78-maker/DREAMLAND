"""
Caderno & Pulso — complemento digital minimalista da prática diária.
A escrita profunda fica no caderno físico; aqui só manutenção rápida e sinais.

Rodar:  streamlit run app.py
Configuração na nuvem: TURSO_DATABASE_URL / TURSO_AUTH_TOKEN (Secrets ou variáveis de ambiente)
"""
import html
from datetime import date

import streamlit as st

from db import agora_sp, get_db, mostrar_erro_conexao

st.set_page_config(page_title="Caderno & Pulso", page_icon="🌿", layout="centered")

# Estilo neutro: funciona tanto no tema claro quanto no escuro do aparelho
st.markdown("""
<style>
.block-container { max-width: 720px; padding-top: 2rem; padding-bottom: 3rem; }
.ancora-card {
    background: rgba(128,128,128,0.07);
    border: 1px solid rgba(128,128,128,0.22);
    border-left: 3px solid #b08d57;
    border-radius: 12px;
    padding: 1.3rem 1.2rem;
    margin: 0.4rem 0 1rem 0;
}
.ancora-cat {
    font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.12em;
    color: #b08d57; margin-bottom: 0.55rem;
}
.ancora-frase { font-family: Georgia, 'Times New Roman', serif; font-size: 1.22rem; line-height: 1.6; }
.dia { font-size: 0.8rem; text-transform: uppercase; letter-spacing: 0.08em; opacity: 0.6; margin: 1.1rem 0 0.2rem 0; }
.item { padding: 0.5rem 0; border-bottom: 1px solid rgba(128,128,128,0.18); line-height: 1.5; }
.meta { font-size: 0.8rem; opacity: 0.65; }
.texto { white-space: pre-wrap; }
</style>
""", unsafe_allow_html=True)

DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
CATEGORIAS_ANCORA = ["Financeiro", "Profissional/Estudos", "Família"]
CATEGORIAS_EVIDENCIA = ["Financeiro", "Estudos/OAB", "Rotina/Trabalho", "Insight"]


def esc(texto) -> str:
    return html.escape(str(texto or ""))


def fmt_data(iso: str) -> str:
    d = date.fromisoformat(iso[:10])
    return f"{DIAS_SEMANA[d.weekday()]} · {d.strftime('%d/%m/%Y')}"


def pontos(n: int) -> str:
    n = int(n or 0)
    return "●" * n + "○" * (5 - n)


try:
    db = get_db()
except Exception as e:
    mostrar_erro_conexao(e)
    st.stop()


# ==========================================
# CALLBACKS (rodam antes do redesenho da tela)
# ==========================================
def cb_alternar_ancora(ancora_id: int) -> None:
    ativa = 1 if st.session_state.get(f"ativa_{ancora_id}") else 0
    get_db().execute("UPDATE pulso_ancoras SET ativa = ? WHERE id = ?", (ativa, ancora_id))


def cb_nova_ancora() -> None:
    categoria = (st.session_state.get("nova_cat") or "").strip()
    frase = (st.session_state.get("nova_frase") or "").strip()
    if not categoria or not frase:
        st.session_state.msg_ancora = ("warning", "Preencha categoria e frase.")
        return
    get_db().execute(
        "INSERT INTO pulso_ancoras (categoria, frase_presente, ativa, criado_em) VALUES (?, ?, 1, ?)",
        (categoria, frase, agora_sp().isoformat(timespec="seconds")),
    )
    st.session_state.nova_frase = ""
    st.session_state.msg_ancora = ("success", "Frase-âncora cadastrada.")


def cb_evidencia() -> None:
    descricao = (st.session_state.get("ev_desc") or "").strip()
    if not descricao:
        st.session_state.msg_ev = ("warning", "Descreva o sinal em uma linha.")
        return
    get_db().execute(
        "INSERT INTO evidencias (data_evidencia, categoria, descricao, impacto, criado_em) VALUES (?, ?, ?, ?, ?)",
        (
            st.session_state.ev_data.isoformat(),
            st.session_state.ev_cat,
            descricao,
            int(st.session_state.ev_impacto),
            agora_sp().isoformat(timespec="seconds"),
        ),
    )
    st.session_state.ev_desc = ""
    st.session_state.ev_impacto = 3
    st.session_state.msg_ev = ("success", "Sinal registrado.")


def cb_revisao() -> None:
    original = (st.session_state.get("rev_original") or "").strip()
    revisada = (st.session_state.get("rev_revisada") or "").strip()
    if not original or not revisada:
        st.session_state.msg_rev = ("warning", "Preencha a cena original e a cena revisada.")
        return
    get_db().execute(
        """INSERT INTO revisoes_noturnas
           (data_revisao, cena_original, cena_revisada_presente, estado_final, criado_em)
           VALUES (?, ?, ?, ?, ?)""",
        (
            st.session_state.rev_data.isoformat(),
            original,
            revisada,
            (st.session_state.get("rev_estado") or "").strip(),
            agora_sp().isoformat(timespec="seconds"),
        ),
    )
    st.session_state.rev_original = ""
    st.session_state.rev_revisada = ""
    st.session_state.rev_estado = ""
    st.session_state.msg_rev = ("success", "Revisão guardada. Boa noite.")


def mostrar_msg(chave: str) -> None:
    msg = st.session_state.pop(chave, None)
    if msg:
        getattr(st, msg[0])(msg[1])


# ==========================================
# INTERFACE
# ==========================================
st.title("Caderno & Pulso")
aba_pulso, aba_radar, aba_revisao = st.tabs(["⚡ Pulso Diário", "📡 Radar de Evidências", "🌙 Revisão Noturna"])

# ------------------------------------------
# ⚡ PULSO DIÁRIO
# ------------------------------------------
with aba_pulso:
    ancoras = db.execute(
        "SELECT id, categoria, frase_presente FROM pulso_ancoras WHERE ativa = 1 ORDER BY id"
    ).rows
    mapa = {r[0]: (r[1], r[2]) for r in ancoras}

    if not mapa:
        st.info("Nenhuma frase-âncora ativa. Ative ou cadastre uma em “Gerenciar frases-âncora”.")
    else:
        ancora_id = st.selectbox(
            "Âncora",
            options=list(mapa.keys()),
            format_func=lambda i: f"{mapa[i][0]} — {mapa[i][1][:48]}…",
            key="ancora_sel",
            label_visibility="collapsed",
        )
        categoria, frase = mapa[ancora_id]
        st.markdown(
            f'<div class="ancora-card"><div class="ancora-cat">{esc(categoria)}</div>'
            f'<div class="ancora-frase">{esc(frase)}</div></div>',
            unsafe_allow_html=True,
        )

        col_calma, col_botao = st.columns([3, 2], vertical_alignment="bottom")
        with col_calma:
            calma = st.radio("Calma", [1, 2, 3, 4, 5], index=2, horizontal=True, key="calma_pulso")
        with col_botao:
            ancorar = st.button("Ancorar agora", type="primary", use_container_width=True)

        if ancorar:
            agora = agora_sp()
            db.execute(
                "INSERT INTO pulso_registros (ancora_id, data_registro, sentimento_calma, criado_em) VALUES (?, ?, ?, ?)",
                (ancora_id, agora.date().isoformat(), int(calma), agora.isoformat(timespec="seconds")),
            )
            st.toast(f"Ancorado às {agora.strftime('%H:%M')}", icon="⚡")

    hoje = agora_sp().date().isoformat()
    pulsos_hoje = db.execute(
        """SELECT r.criado_em, a.categoria, r.sentimento_calma
           FROM pulso_registros r LEFT JOIN pulso_ancoras a ON a.id = r.ancora_id
           WHERE r.data_registro = ? ORDER BY r.criado_em""",
        (hoje,),
    ).rows
    if pulsos_hoje:
        resumo = "  ·  ".join(f"{r[0][11:16]} {esc(r[1])} {pontos(r[2])}" for r in pulsos_hoje)
        st.markdown(f'<div class="meta">Hoje: {resumo}</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="meta">Nenhum pulso registrado hoje.</div>', unsafe_allow_html=True)

    st.write("")
    with st.expander("Histórico de pulsos"):
        historico = db.execute(
            """SELECT r.data_registro, r.criado_em, a.categoria, r.sentimento_calma
               FROM pulso_registros r LEFT JOIN pulso_ancoras a ON a.id = r.ancora_id
               ORDER BY r.criado_em DESC LIMIT 90"""
        ).rows
        if not historico:
            st.caption("Ainda sem registros.")
        dia_atual = None
        for r in historico:
            if r[0] != dia_atual:
                dia_atual = r[0]
                st.markdown(f'<div class="dia">{fmt_data(dia_atual)}</div>', unsafe_allow_html=True)
            st.markdown(
                f'<div class="item">{r[1][11:16]} · {esc(r[2])} <span class="meta">calma {pontos(r[3])}</span></div>',
                unsafe_allow_html=True,
            )

    with st.expander("Gerenciar frases-âncora"):
        mostrar_msg("msg_ancora")
        st.selectbox(
            "Categoria",
            CATEGORIAS_ANCORA,
            key="nova_cat",
            accept_new_options=True,
            help="Escolha uma categoria ou digite uma nova.",
        )
        st.text_area("Frase no presente", key="nova_frase", height=90)
        st.button("Cadastrar frase", on_click=cb_nova_ancora)

        st.divider()
        st.caption("Ativar / desativar")
        for aid, cat, txt, ativa in db.execute(
            "SELECT id, categoria, frase_presente, ativa FROM pulso_ancoras ORDER BY id"
        ).rows:
            st.toggle(
                f"{cat} — {txt[:60]}{'…' if len(txt) > 60 else ''}",
                value=bool(ativa),
                key=f"ativa_{aid}",
                on_change=cb_alternar_ancora,
                args=(aid,),
            )

# ------------------------------------------
# 📡 RADAR DE EVIDÊNCIAS
# ------------------------------------------
with aba_radar:
    if "ev_data" not in st.session_state:
        st.session_state.ev_data = agora_sp().date()
    if "ev_impacto" not in st.session_state:
        st.session_state.ev_impacto = 3

    st.text_input("Sinal", key="ev_desc", placeholder="Ex.: sobrou R$ 200 no fim do mês sem esforço")
    c1, c2 = st.columns(2)
    with c1:
        st.selectbox("Categoria", CATEGORIAS_EVIDENCIA, key="ev_cat")
    with c2:
        st.date_input("Data", key="ev_data", format="DD/MM/YYYY")
    st.radio("Impacto", [1, 2, 3, 4, 5], horizontal=True, key="ev_impacto")
    st.button("Registrar sinal", type="primary", use_container_width=True, on_click=cb_evidencia)
    mostrar_msg("msg_ev")

    st.divider()
    filtro = st.segmented_control(
        "Filtrar", ["Todas"] + CATEGORIAS_EVIDENCIA, default="Todas", key="ev_filtro",
        label_visibility="collapsed",
    )
    if filtro and filtro != "Todas":
        evidencias = db.execute(
            """SELECT data_evidencia, categoria, descricao, impacto FROM evidencias
               WHERE categoria = ? ORDER BY data_evidencia DESC, criado_em DESC LIMIT 100""",
            (filtro,),
        ).rows
    else:
        evidencias = db.execute(
            """SELECT data_evidencia, categoria, descricao, impacto FROM evidencias
               ORDER BY data_evidencia DESC, criado_em DESC LIMIT 100"""
        ).rows

    if not evidencias:
        st.caption("Nenhum sinal registrado ainda.")
    dia_atual = None
    for data_ev, cat, desc, impacto in evidencias:
        if data_ev != dia_atual:
            dia_atual = data_ev
            st.markdown(f'<div class="dia">{fmt_data(data_ev)}</div>', unsafe_allow_html=True)
        st.markdown(
            f'<div class="item"><span class="meta">{esc(cat)} · {pontos(impacto)}</span><br>{esc(desc)}</div>',
            unsafe_allow_html=True,
        )

# ------------------------------------------
# 🌙 REVISÃO NOTURNA
# ------------------------------------------
with aba_revisao:
    if "rev_data" not in st.session_state:
        st.session_state.rev_data = agora_sp().date()

    st.caption("Uma cena do dia, reescrita no presente como você escolhe vivê-la.")
    st.date_input("Data", key="rev_data", format="DD/MM/YYYY")
    st.text_area("Como aconteceu", key="rev_original", height=90)
    st.text_area("Como é agora (no presente)", key="rev_revisada", height=110)
    st.text_input("Estado final", key="rev_estado", placeholder="Ex.: calma, gratidão, tudo resolvido")
    st.button("Guardar revisão", type="primary", use_container_width=True, on_click=cb_revisao)
    mostrar_msg("msg_rev")

    st.divider()
    datas = [r[0] for r in db.execute(
        "SELECT DISTINCT data_revisao FROM revisoes_noturnas ORDER BY data_revisao DESC LIMIT 365"
    ).rows]
    if not datas:
        st.caption("Nenhuma revisão guardada ainda.")
    else:
        data_sel = st.selectbox("Consultar", datas, format_func=fmt_data, key="rev_consulta")
        for criado, original, revisada, estado in db.execute(
            """SELECT criado_em, cena_original, cena_revisada_presente, estado_final
               FROM revisoes_noturnas WHERE data_revisao = ? ORDER BY criado_em""",
            (data_sel,),
        ).rows:
            with st.container(border=True):
                st.markdown(
                    f'<div class="meta">{criado[11:16]}</div>'
                    f'<div class="meta" style="margin-top:.5rem">Como aconteceu</div><div class="texto">{esc(original)}</div>'
                    f'<div class="meta" style="margin-top:.7rem">Como é agora</div><div class="texto">{esc(revisada)}</div>'
                    + (f'<div class="meta" style="margin-top:.7rem">Estado final · {esc(estado)}</div>' if estado else ""),
                    unsafe_allow_html=True,
                )
