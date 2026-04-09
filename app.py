"""VALUE Leads — Streamlit interface."""
import os
import streamlit as st
from database import init_db, migrate_db, count_leads
from scraper import open_session, close_session, login_linkedin, is_logged_in, check_authwall

# Initialize database on every app start
init_db()
migrate_db()

st.set_page_config(page_title="VALUE Leads", layout="wide")
st.title("VALUE Leads")

tab_login, tab_vagas, tab_decisores, tab_exportar = st.tabs(
    ["Login", "Vagas", "Decisores", "Exportar"]
)

# ── Login Tab ──────────────────────────────────────────────
with tab_login:
    st.header("LinkedIn — Sessao")

    col1, col2 = st.columns([1, 2])

    with col1:
        if st.button("Login LinkedIn", use_container_width=True):
            if st.session_state.get("logged_in") and "page" in st.session_state:
                st.info("Sessao ja ativa. Use 'Verificar sessao' para confirmar.")
            else:
                with st.spinner("Abrindo navegador — faca login manualmente..."):
                    try:
                        pw, context, page = open_session()
                        login_linkedin(page)
                        st.session_state["pw"] = pw
                        st.session_state["context"] = context
                        st.session_state["page"] = page
                        st.session_state["logged_in"] = True
                        st.success("Login realizado com sucesso!")
                    except RuntimeError as e:
                        st.error(str(e))
                    except Exception as e:
                        st.error(f"Erro ao abrir navegador: {e}")

        if st.button("Verificar sessao", use_container_width=True):
            if "page" in st.session_state:
                try:
                    logged = is_logged_in(st.session_state["page"])
                    if logged:
                        # Also check for authwall redirect (ABN-04)
                        try:
                            check_authwall(st.session_state["page"])
                        except RuntimeError:
                            logged = False
                            st.error("Sessao LinkedIn expirada — faca login novamente.")
                    st.session_state["logged_in"] = logged
                except Exception:
                    st.session_state["logged_in"] = False
            else:
                st.session_state["logged_in"] = False

            # Verify browser_profile/ directory exists on disk after successful login
            if st.session_state.get("logged_in"):
                from scraper import BROWSER_PROFILE
                if os.path.exists(BROWSER_PROFILE):
                    st.info("browser_profile/ verificado no disco.")
                else:
                    st.warning("browser_profile/ nao encontrado no disco.")

    with col2:
        if st.session_state.get("logged_in"):
            st.success("Sessao ativa")
        else:
            st.warning("Nao logado — clique em Login LinkedIn")

    # Lead count always visible (STR-02 preparation)
    st.metric("Leads no banco", count_leads())

# ── Vagas Tab (stub) ──────────────────────────────────────
with tab_vagas:
    st.header("Vagas")
    st.info("Disponivel na Fase 4.")

# ── Decisores Tab (stub) ──────────────────────────────────
with tab_decisores:
    st.header("Decisores")
    st.info("Disponivel na Fase 2.")

# ── Exportar Tab (stub) ──────────────────────────────────
with tab_exportar:
    st.header("Exportar")
    st.info("Disponivel na Fase 3.")
