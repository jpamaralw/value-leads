"""VALUE Leads - Streamlit interface."""
import os

import streamlit as st

from database import count_leads, init_db, migrate_db, save_lead
from scraper import (
    BROWSER_PROFILE,
    MAX_DECISORES_BATCH,
    anti_ban_delay,
    check_authwall,
    close_session,
    is_logged_in,
    login_linkedin,
    open_session,
    restore_session,
    scrape_decisor_profile,
)

# Initialize database on every app start
init_db()
migrate_db()

st.set_page_config(page_title="VALUE Leads", layout="wide")
st.title("VALUE Leads")

tab_login, tab_vagas, tab_decisores, tab_exportar = st.tabs(
    ["Login", "Vagas", "Decisores", "Exportar"]
)


with tab_login:
    st.header("LinkedIn - Sessao")

    col1, col2 = st.columns([1, 2])

    with col1:
        if st.button("Login LinkedIn", use_container_width=True):
            if st.session_state.get("logged_in"):
                st.info("Sessao ja ativa. Use 'Verificar sessao' para confirmar.")
            else:
                with st.spinner("Abrindo navegador - faca login manualmente..."):
                    pw = context = page = None
                    try:
                        pw, context, page = open_session()
                        login_linkedin(page)
                        st.session_state["logged_in"] = True
                        st.success("Login realizado com sucesso!")
                    except RuntimeError as e:
                        st.session_state["logged_in"] = False
                        st.error(str(e))
                    except Exception as e:
                        st.session_state["logged_in"] = False
                        st.error(f"Erro ao abrir navegador: {e}")
                    finally:
                        if pw and context:
                            close_session(pw, context)

        if st.button("Verificar sessao", use_container_width=True):
            pw = context = page = None
            try:
                if not os.path.exists(BROWSER_PROFILE):
                    raise RuntimeError(
                        "Nenhuma sessao salva encontrada. Faca login na aba Login."
                    )

                pw, context, page = restore_session()
                logged = is_logged_in(page)
                if logged:
                    check_authwall(page)
                st.session_state["logged_in"] = logged
            except RuntimeError as e:
                st.session_state["logged_in"] = False
                st.error(str(e))
            except Exception as e:
                st.session_state["logged_in"] = False
                st.error(f"Erro ao verificar sessao: {e}")
            finally:
                if pw and context:
                    close_session(pw, context)

            if st.session_state.get("logged_in"):
                if os.path.exists(BROWSER_PROFILE):
                    st.info("browser_profile/ verificado no disco.")
                else:
                    st.warning("browser_profile/ nao encontrado no disco.")

    with col2:
        if st.session_state.get("logged_in"):
            st.success("Sessao ativa")
        else:
            st.warning("Nao logado - clique em Login LinkedIn")

    st.metric("Leads no banco", count_leads())


with tab_vagas:
    st.header("Vagas")
    st.info("Disponivel na Fase 4.")


with tab_decisores:
    st.header("Decisores")
    st.caption(
        f"Cole ate {MAX_DECISORES_BATCH} URLs de perfis do LinkedIn, uma por linha."
    )

    decisores_input = st.text_area(
        "URLs dos perfis",
        value=st.session_state.get("decisores_input", ""),
        height=220,
        placeholder=(
            "https://www.linkedin.com/in/exemplo-1/\n"
            "https://www.linkedin.com/in/exemplo-2/"
        ),
    )
    st.session_state["decisores_input"] = decisores_input

    if st.button("Iniciar scraping de decisores", use_container_width=True):
        raw_urls = [line.strip() for line in decisores_input.splitlines() if line.strip()]
        st.session_state["decisores_results"] = []
        st.session_state["decisores_logs"] = []

        if not raw_urls:
            st.error("Cole pelo menos uma URL de perfil.")
        elif len(raw_urls) > MAX_DECISORES_BATCH:
            st.error(f"Limite por execucao: {MAX_DECISORES_BATCH} URLs.")
        else:
            progress_bar = st.progress(0)
            progress_text = st.empty()
            log_placeholder = st.empty()

            results = []
            logs = []
            inserted_count = 0
            duplicate_count = 0
            error_count = 0
            processed_count = 0
            total = len(raw_urls)
            interrupted = False

            pw = context = page = None
            try:
                if not os.path.exists(BROWSER_PROFILE):
                    raise RuntimeError(
                        "Nenhuma sessao salva encontrada. Faca login na aba Login."
                    )

                pw, context, page = restore_session()
                if not is_logged_in(page):
                    raise RuntimeError(
                        "Sessao LinkedIn nao esta ativa. Faca login novamente."
                    )
                check_authwall(page)
                st.session_state["logged_in"] = True

                for index, raw_url in enumerate(raw_urls, start=1):
                    progress_text.write(f"Processando {index}/{total}: {raw_url}")
                    try:
                        lead = scrape_decisor_profile(page, raw_url)
                        inserted = save_lead(lead)

                        results.append(
                            {
                                "nome": lead["nome"],
                                "cargo": lead["cargo"],
                                "empresa": lead["empresa"],
                                "localizacao": lead["localizacao"],
                                "url_perfil": lead["url_perfil"],
                                "cnpj": lead["cnpj"],
                                "fonte": lead["fonte"],
                                "status_db": "novo" if inserted else "duplicado",
                            }
                        )
                        logs.append(
                            {
                                "url": raw_url,
                                "status": "ok",
                                "detalhe": (
                                    "Lead salvo no banco."
                                    if inserted
                                    else "Lead ja existia no banco."
                                ),
                            }
                        )
                        if inserted:
                            inserted_count += 1
                        else:
                            duplicate_count += 1
                    except ValueError as e:
                        error_count += 1
                        logs.append(
                            {"url": raw_url, "status": "erro", "detalhe": str(e)}
                        )
                    except RuntimeError as e:
                        error_count += 1
                        logs.append(
                            {"url": raw_url, "status": "erro", "detalhe": str(e)}
                        )
                        if "Sessao LinkedIn expirada" in str(e):
                            st.session_state["logged_in"] = False
                            interrupted = True
                            processed_count += 1
                            log_placeholder.dataframe(logs, use_container_width=True)
                            progress_bar.progress(index / total)
                            break
                    except Exception as e:
                        error_count += 1
                        logs.append(
                            {
                                "url": raw_url,
                                "status": "erro",
                                "detalhe": f"Falha inesperada: {e}",
                            }
                        )

                    processed_count += 1
                    log_placeholder.dataframe(logs, use_container_width=True)
                    progress_bar.progress(index / total)

                    if index < total and not interrupted:
                        anti_ban_delay()
            except RuntimeError as e:
                st.session_state["logged_in"] = False
                st.error(str(e))
            except Exception as e:
                st.session_state["logged_in"] = False
                st.error(f"Falha inesperada: {e}")
            finally:
                if pw and context:
                    close_session(pw, context)

            st.session_state["decisores_results"] = results
            st.session_state["decisores_logs"] = logs

            if interrupted:
                progress_text.write("Execucao interrompida antes do fim do lote.")
                st.warning("Lote interrompido por perda de sessao do LinkedIn.")
            elif processed_count:
                progress_text.write("Execucao concluida.")

            col_a, col_b, col_c, col_d = st.columns(4)
            col_a.metric("Processadas", processed_count)
            col_b.metric("Novas", inserted_count)
            col_c.metric("Duplicadas", duplicate_count)
            col_d.metric("Erros", error_count)
            st.metric("Leads no banco", count_leads())

    st.subheader("Resultados")
    st.dataframe(st.session_state.get("decisores_results", []), use_container_width=True)

    st.subheader("Log do lote")
    st.dataframe(st.session_state.get("decisores_logs", []), use_container_width=True)


with tab_exportar:
    st.header("Exportar")
    st.info("Disponivel na Fase 3.")
