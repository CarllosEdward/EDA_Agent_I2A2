import streamlit as st
import pandas as pd
from utils.apr_manager import APRManager
from database.db_manager import DBManager
import os
import tempfile
import json
from datetime import datetime

st.set_page_config(page_title="Gestão de APR", page_icon="📑", layout="wide")

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;800&display=swap');
:root{
  --bg:#0f1720;
  --panel:#0b1220;
  --muted:#93a3b8;
  --accent:#7c5cff;
}

html, body, [class*="css"]  {
    font-family: 'Inter', system-ui;
    background-color: var(--bg) !important;
    color: #e6eef8 !important;
}

.stButton > button {
    background: linear-gradient(90deg, var(--accent), #5b3bfc) !important;
    color: white !important;
    border: none !important;
}
</style>
""", unsafe_allow_html=True)

st.title("📑 Gestão de APR - Análise Preliminar de Risco")

# Initialize managers
if 'apr_manager' not in st.session_state:
    # Try to initialize with available keys
    try:
        st.session_state.apr_manager = APRManager(llm_provider="openai") # Defaulting to OpenAI for vision
    except Exception as e:
        st.error(f"Erro ao inicializar APR Manager: {e}. Verifique as chaves de API.")

if 'db_manager' not in st.session_state:
    st.session_state.db_manager = DBManager()

# Tabs
tab1, tab2, tab3 = st.tabs(["📤 Upload & Extração", "💾 Banco de Dados", "🤖 Assistente de Preenchimento"])

with tab1:
    st.header("Upload de Documento APR")
    st.info("Suporta arquivos PDF digitais ou digitalizados (scaneados).")

    uploaded_file = st.file_uploader("Selecione o arquivo PDF da APR", type=["pdf"])

    if uploaded_file is not None:
        if st.button("Processar Documento"):
            with st.spinner("Processando documento... Isso pode levar alguns segundos (OCR/IA)."):
                try:
                    # Save temp file
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        tmp_path = tmp_file.name

                    # Process
                    extracted_data = st.session_state.apr_manager.process_apr(tmp_path, uploaded_file.name)

                    # Cleanup
                    os.unlink(tmp_path)

                    if extracted_data:
                        st.session_state.current_extracted_apr = extracted_data
                        st.success("Dados extraídos com sucesso!")
                    else:
                        st.error("Falha ao extrair dados. Verifique o documento.")

                except Exception as e:
                    st.error(f"Erro durante o processamento: {str(e)}")

    # Display Extracted Data for Edit/Confirmation
    if 'current_extracted_apr' in st.session_state:
        st.markdown("---")
        st.subheader("Revisão dos Dados Extraídos")

        data = st.session_state.current_extracted_apr

        with st.form("apr_review_form"):
            col1, col2 = st.columns(2)

            with col1:
                desc = st.text_area("Descrição do Serviço", value=data.get('description', ''))
                local = st.text_input("Local", value=data.get('location', ''))
                empresa = st.text_input("Empresa Executante", value=data.get('executing_company', ''))

            with col2:
                data_doc = st.text_input("Data", value=data.get('date', ''))
                os_num = st.text_input("Nº OS", value=data.get('os_number', ''))
                tipo = st.text_input("Tipo de Ação", value=data.get('action_type', ''))

            st.subheader("Riscos e Medidas")
            risks_json = json.dumps(data.get('risks_and_measures', []), indent=2, ensure_ascii=False)
            risks_input = st.text_area("JSON de Riscos (Editável)", value=risks_json, height=300)

            st.subheader("Equipe")
            team_json = json.dumps(data.get('team', []), indent=2, ensure_ascii=False)
            team_input = st.text_area("JSON da Equipe (Editável)", value=team_json, height=150)

            submitted = st.form_submit_button("💾 Salvar no Banco de Dados")

            if submitted:
                try:
                    # Update data object with form values
                    data['description'] = desc
                    data['location'] = local
                    data['executing_company'] = empresa
                    data['date'] = data_doc
                    data['os_number'] = os_num
                    data['action_type'] = tipo
                    data['risks_and_measures'] = json.loads(risks_input)
                    data['team'] = json.loads(team_input)

                    # Save to DB
                    st.session_state.db_manager.add_apr(data)
                    st.success("APR registrada no banco de dados com sucesso!")

                    # Clear state to allow new upload
                    del st.session_state.current_extracted_apr
                    st.rerun()

                except json.JSONDecodeError:
                    st.error("Erro no formato JSON dos Riscos ou Equipe. Verifique a sintaxe.")
                except Exception as e:
                    st.error(f"Erro ao salvar: {e}")

with tab2:
    st.header("Banco de Dados de APRs")

    if st.button("Atualizar Lista"):
        st.rerun()

    aprs = st.session_state.db_manager.get_all_aprs()

    if not aprs:
        st.info("Nenhuma APR registrada ainda.")
    else:
        # Simple table view
        data_rows = []
        for apr in aprs:
            data_rows.append({
                "ID": apr.id,
                "Data": apr.date,
                "Descrição": apr.description,
                "Local": apr.location,
                "Empresa": apr.executing_company,
                "Arquivo Original": apr.original_filename
            })

        st.dataframe(pd.DataFrame(data_rows), use_container_width=True)

        # Detail view
        st.markdown("---")
        st.subheader("Detalhes da APR")
        selected_id = st.selectbox("Selecione uma APR para ver detalhes:", [a.id for a in aprs], format_func=lambda x: f"APR #{x}")

        if selected_id:
            selected_apr = st.session_state.db_manager.get_apr_by_id(selected_id)
            if selected_apr:
                st.write(f"**Descrição:** {selected_apr.description}")
                st.write(f"**Riscos e Medidas:**")

                # Format risks as a table
                if selected_apr.risks_and_measures:
                    st.table(pd.DataFrame(selected_apr.risks_and_measures))
                else:
                    st.warning("Sem riscos registrados.")

with tab3:
    st.header("🤖 Assistente de Preenchimento (Predição)")
    st.markdown("Descreva o serviço para receber sugestões de Riscos e Medidas preventivas baseadas no histórico e normas.")

    service_description = st.text_area("Descrição do Serviço a ser realizado:", height=100, placeholder="Ex: Troca de válvula em tubulação de vapor em altura...")

    if st.button("Gerar Sugestões"):
        if not service_description:
            st.warning("Por favor, descreva o serviço.")
        else:
            with st.spinner("Analisando serviço e gerando sugestões..."):
                try:
                    # Using the same APRManager to access LLM
                    # Ideally we would move this logic to APRManager or a PredictionAgent
                    llm = st.session_state.apr_manager._get_llm()

                    prompt = f"""
                    Atue como um Especialista em Segurança do Trabalho.
                    Baseado na descrição do serviço abaixo, sugira os perigos/riscos e as medidas de controle/prevenção necessárias para uma APR (Análise Preliminar de Risco).

                    DESCRIÇÃO DO SERVIÇO:
                    {service_description}

                    Retorne a resposta no formato JSON compatível com nossa estrutura:
                    [
                        {{
                            "step": "Etapa sugerida",
                            "risks": "Risco identificado",
                            "measures": "Medida de prevenção"
                        }},
                        ...
                    ]
                    """

                    messages = [HumanMessage(content=prompt)]
                    response = llm.invoke(messages)
                    content = response.content.replace('```json', '').replace('```', '').strip()

                    suggestions = json.loads(content)

                    st.success("Sugestões Geradas:")
                    st.table(pd.DataFrame(suggestions))

                    # Option to convert to editable JSON for copying
                    with st.expander("Ver JSON para cópia"):
                        st.code(json.dumps(suggestions, indent=2, ensure_ascii=False), language="json")

                except Exception as e:
                    st.error(f"Erro ao gerar sugestões: {e}")
