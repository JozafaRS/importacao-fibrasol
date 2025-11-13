import streamlit as st
import pandas as pd
from pandas.api.types import is_datetime64_any_dtype
import bitrix
import phonenumbers
from phonenumbers import PhoneNumberFormat
from math import ceil
from json import loads

def normalizar_telefone(numero_raw, ddi_padrao="BR"):
    """Normaliza um número de telefone para o formato E.164 (+DDI DDD NNNNNNNNN)."""
    try:
        telefone_objeto = phonenumbers.parse(numero_raw, ddi_padrao)
        
        if phonenumbers.is_valid_number(telefone_objeto):
            return phonenumbers.format_number(telefone_objeto, PhoneNumberFormat.E164)
        else:
            return None
            
    except phonenumbers.NumberParseException:
        return None # Retorna None se a string não puder ser analisada

def validar_data_frame(df: pd.DataFrame) -> bool:
    COLUNAS_MODELO = [
        'Código do Cliente',
        'Nome',
        'Logradouro',
        'Bairro',
        'Cidade',
        'UF',
        'Telefone',
        'Data da Última Compra',
        'Bloqueio',
        'Motivo',
        'Rota',
        'Código do RCA',
        'Nome do RCA',
        'Vendedor',
        'ID do Responsável'
    ]

    if not df.columns.equals(pd.Index(COLUNAS_MODELO)):
        return False
    
    return is_datetime64_any_dtype(df['Data da Última Compra'])

def busca_em_parcelas(codigos: list, tamanho_parcela=400):
    numero_parcelas = ceil(len(codigos) / tamanho_parcela)

    negocios = []

    i = 0
    while True:
        if i >= numero_parcelas:
            break

        inicio = tamanho_parcela * i
        fim = tamanho_parcela * (i + 1)
        
        indices = codigos[inicio: fim]
        cards = bitrix.deal_list(
            {
                "CATEGORY_ID": [0, 14], 
                "UF_CRM_1716208405435": indices
            }, ["UF_CRM_1716208405435"]
        )

        negocios.extend(cards)

        i += 1

    return negocios

def upload_page():
    col1, col2 = st.columns(2, gap='large')

    col1.title("Selecionar arquivo")
    col2.title("Status")
    with col1:
        arquivo = st.file_uploader("Planilha", ["xlsx", "csv"])

        if arquivo:
            nome_arquivo = arquivo.name
            if nome_arquivo.endswith(".csv"):
                funcao = pd.read_csv
            elif nome_arquivo.endswith(".xlsx"):
                funcao = pd.read_excel
            else:
                st.error("Arquivo possui uma extensão não suportada!")
                st.stop()

            try:
                df = funcao(arquivo, dtype={"Telefone": str, "Código do Cliente": str})
            except Exception as e:
                st.error(f"Não foi possível ler o arquivo. Error: {e}")
                st.stop()

            if not validar_data_frame(df):
                st.error("A planilha não atende ao modelo esperado.")
                st.stop()
        importar_btn = st.button("Importar")

        if importar_btn:
            with col2:
                with st.spinner("Buscando negócios...", show_time=True):
                    negocios_existentes = busca_em_parcelas(df['Código do Cliente'].dropna().to_list())
                st.success(f"{len(negocios_existentes)} negócios encontrados")

                negocios_dict = {
                    negocio.get("UF_CRM_1716208405435"): negocio 
                    for negocio in negocios_existentes 
                    if negocio.get("UF_CRM_1716208405435")
                }

                with st.spinner("Importando novos negócios...", show_time=True):
                    vendedores = {}
                    total_criados = 0

                    for i, row in df.iterrows():
                        dados = loads(row.to_json(date_format='iso'))

                        codigo_cliente = dados.get('Código do Cliente')

                        if not codigo_cliente:
                            continue
                        
                        if str(codigo_cliente) in negocios_dict:
                            continue
                        
                        telefone = normalizar_telefone(str(dados.get('Telefone')))
                        nome = dados.get('Nome')
                        vendedor = dados.get('Vendedor')

                        total_criados += 1
                        info_vendedor = vendedores.get(vendedor)
                        if info_vendedor:
                            vendedores[vendedor] = info_vendedor + 1
                        else:
                            vendedores[vendedor] = 1

                        contato_info = {"NAME": nome}
                        if telefone:
                            contato_info["PHONE"] = [{"VALUE": telefone, "VALUE_TYPE": "WORK"}]
                        
                        novo_contato = bitrix.contact_add(contato_info)
                        
                        novo_negocio = {
                            "TITLE": nome,
                            "CONTACT_IDS": [novo_contato],
                            "CATEGORY_ID": 14,
                            "STAGE_ID": "C14:UC_V4CES4",
                            "UF_CRM_1716208405435": dados.get('Código do Cliente'),
                            "UF_CRM_1715104687793": dados.get('Logradouro'),
                            "UF_CRM_1715104777446": dados.get('Bairro'),
                            "UF_CRM_1715104786324": dados.get('Cidade'),
                            "UF_CRM_1715104827405": dados.get('UF'),
                            "UF_CRM_1713364187061": dados.get('Data da Última Compra'),
                            "UF_CRM_1732536297156": dados.get('Bloqueio'),
                            "UF_CRM_1732536313116": dados.get('Motivo'),
                            "UF_CRM_1716984574396": dados.get('Rota'),
                            "UF_CRM_1720460991244": dados.get('Código do RCA'),
                            "UF_CRM_1728918228966": dados.get('Nome do RCA'),
                            "ASSIGNED_BY_ID": dados.get('ID do Responsável'),
                            "SOURCE_ID": "RC_GENERATOR"
                        }

                        bitrix.deal_add(novo_negocio)
                    
                    for chave, valor in vendedores.items():
                        st.info(f"{valor} negócios atribuidos ao vendedor {chave}.")
                    st.success(f"Um total de {total_criados} negócios criados.")


def main():
    upload_page()

if __name__ == "__main__":
    main()