import streamlit as st
import pandas as pd
from datetime import datetime
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

# --- Configuração da página ---
st.set_page_config(page_title="Consulta de Processos - SAS", layout="wide")
st.title("🔎 Consulta de Processos - Base de Dados Local")

# --- Leitura da base local ---
CSV_PATH = "Processos.csv"

@st.cache_data
def carregar_base():
    encodings = ["utf-8", "latin1", "windows-1252", "iso-8859-1"]
    for enc in encodings:
        try:
            return pd.read_csv(CSV_PATH, sep=",", dtype=str, encoding=enc)
        except Exception:
            continue
    st.error("❌ Erro ao ler o arquivo CSV.")
    return pd.DataFrame()

df = carregar_base()
st.success(f"✅ Base carregada com {len(df):,} registros.")

# --- Campo de pesquisa ---
processo = st.text_input("Digite o número do PROCESSO para consulta:")

if processo:
    resultado = df[df["PROCESSO"].astype(str).str.strip() == processo.strip()]
    
    if not resultado.empty:
        st.subheader(f"📄 Resultado da consulta para o processo: {processo}")
        
        # --- Formata valores monetários na exibição ---
        df_exibir = resultado.copy()
        for col in ["VLR_INFORMADO", "VLR_PAGO", "VLR_GLOSA"]:
            if col in df_exibir.columns:
                df_exibir[col] = pd.to_numeric(df_exibir[col], errors="coerce").fillna(0)
                df_exibir[col] = df_exibir[col].apply(lambda x: f"R$ {x:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
        
        st.dataframe(df_exibir, use_container_width=True)

        # --- Totais ---
        totais = {}
        for col in ["VLR_INFORMADO", "VLR_PAGO", "VLR_GLOSA"]:
            if col in resultado.columns:
                resultado[col] = pd.to_numeric(resultado[col], errors="coerce").fillna(0)
                totais[col] = resultado[col].sum()

        st.markdown(f"""
        ### 💰 Totais do Processo
        - **Valor Informado:** R$ {totais.get("VLR_INFORMADO", 0):,.2f}  
        - **Valor Pago:** R$ {totais.get("VLR_PAGO", 0):,.2f}  
        - **Valor Glosado:** R$ {totais.get("VLR_GLOSA", 0):,.2f}
        """)

        # --- Função para gerar PDF ---
        def gerar_pdf(dados, processo, totais):
            buffer = BytesIO()
            doc = SimpleDocTemplate(
                buffer,
                pagesize=landscape(A4),
                leftMargin=25,
                rightMargin=25,
                topMargin=50,
                bottomMargin=60
            )

            styles = getSampleStyleSheet()
            estilo_titulo = ParagraphStyle("Titulo", parent=styles["Heading1"], fontSize=12, alignment=1, spaceAfter=12)
            estilo_normal = ParagraphStyle("Normal", parent=styles["Normal"], fontSize=9)
            estilo_tabela = ParagraphStyle("Tabela", parent=styles["Normal"], fontSize=8)

            elementos = []

            # --- Cabeçalho ---
            data_atual = datetime.now().strftime("%d/%m/%Y")
            titulo = Paragraph("<b>Instituto de Atenção à Saúde e Bem-estar dos Servidores do Estado de Pernambuco</b>", estilo_titulo)
            elementos.append(titulo)
            elementos.append(Paragraph(f"Data de Emissão: {data_atual}", estilo_normal))
            elementos.append(Spacer(1, 10))

            # --- Informações do processo ---
            cpf_cnpj = dados["CPF_CNPJ_PRESTADOR"].iloc[0] if "CPF_CNPJ_PRESTADOR" in dados.columns else ""
            nome_prestador = dados["NM_PRESTADOR"].iloc[0] if "NM_PRESTADOR" in dados.columns else ""
            elementos.append(Paragraph(f"<b>Processo:</b> {processo}", estilo_normal))
            elementos.append(Paragraph(f"<b>Prestador:</b> {nome_prestador}", estilo_normal))
            elementos.append(Paragraph(f"<b>CPF/CNPJ:</b> {cpf_cnpj}", estilo_normal))
            elementos.append(Spacer(1, 10))

            # --- Tabela ---
            colunas = [
                "CD_PROCEDIMENTO", "NM_PROCEDIMENTO", "DT_PRODUCAO",
                "VLR_INFORMADO", "VLR_PAGO", "VLR_GLOSA"
            ]
            dados_tabela = [colunas]
            for _, linha in dados[colunas].iterrows():
                linha_formatada = []
                for col in colunas:
                    if col in ["VLR_INFORMADO", "VLR_PAGO", "VLR_GLOSA"]:
                        try:
                            val = float(linha[col])
                            linha_formatada.append(f"R$ {val:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."))
                        except:
                            linha_formatada.append("R$ 0,00")
                    else:
                        linha_formatada.append(str(linha[col]))
                dados_tabela.append(linha_formatada)

            tabela = Table(dados_tabela, repeatRows=1)
            tabela.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),  # Fundo cinza no cabeçalho
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.black),       # Texto preto
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 6),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ]))

            elementos.append(tabela)
            elementos.append(Spacer(1, 15))

            # --- Totais ---
            elementos.append(Paragraph(f"<b>Total Informado:</b> R$ {totais.get('VLR_INFORMADO', 0):,.2f}", estilo_normal))
            elementos.append(Paragraph(f"<b>Total Pago:</b> R$ {totais.get('VLR_PAGO', 0):,.2f}", estilo_normal))
            elementos.append(Paragraph(f"<b>Total Glosado:</b> R$ {totais.get('VLR_GLOSA', 0):,.2f}", estilo_normal))
            elementos.append(Spacer(1, 15))

            # --- Rodapé com logo ---
            def rodape(canvas, doc):
                largura, altura = landscape(A4)
                try:
                    logo = Image("maida.png", width=60, height=25)
                    logo.drawOn(canvas, 30, 20)
                except:
                    pass
                rodape_texto = "Sistema de Auditoria de Contas - Assistência em Saúde / Gerado automaticamente em " + data_atual
                canvas.setFont("Helvetica", 8)
                canvas.drawRightString(largura - 30, 30, rodape_texto)

            doc.build(elementos, onFirstPage=rodape, onLaterPages=rodape)
            pdf = buffer.getvalue()
            buffer.close()
            return pdf

        # --- Botões de exportação ---
        pdf_data = gerar_pdf(resultado, processo, totais)
        st.download_button(
            label="📄 Baixar PDF",
            data=pdf_data,
            file_name=f"Relatorio_Processo_{processo}.pdf",
            mime="application/pdf",
        )

        csv_data = resultado.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📊 Baixar CSV",
            data=csv_data,
            file_name=f"Processo_{processo}.csv",
            mime="text/csv",
        )

    else:
        st.warning("Nenhum registro encontrado para esse processo.")
else:
    st.info("👈 Digite um número de processo para começar.")
