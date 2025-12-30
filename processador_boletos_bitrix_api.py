"""
Processador de Boletos e Comprovantes com OCR
Versão: 3.1 - API Bitrix24 para VPS Linux
============================================
Cliente: Shopping do Lubrificante
"""

import os
import re
import time
import json
import tempfile
import requests
from datetime import datetime

import pdfplumber
from PyPDF2 import PdfReader, PdfWriter

# OCR
try:
    from pdf2image import convert_from_path
    import pytesseract
    OCR_DISPONIVEL = True
except ImportError:
    OCR_DISPONIVEL = False

# ============================================================================
# CONFIGURAÇÃO
# ============================================================================

BITRIX_WEBHOOK = "https://azenhaconsultoria.bitrix24.com.br/rest/1909/xxxx/"
PASTA_RAIZ_ID = xxxx

NOMES_PASTA_COMPROVANTES = ["0 - Comprovantes", "0- Comprovantes"]
NOME_PASTA_ORIGINAIS = "_Processados"
INTERVALO_VARREDURA = 30

PASTA_TEMP = os.path.join(tempfile.gettempdir(), "processador_boletos")
ARQUIVO_HISTORICO = os.path.join(tempfile.gettempdir(), "processador_boletos_historico.json")

ARQUIVOS_PROCESSADOS = set()

# ============================================================================
# LOGGING
# ============================================================================

def log(msg, nivel="INFO"):
    """Log formatado com timestamp."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] [{nivel}] {msg}")

def log_sucesso(msg):
    log(f"✓ {msg}", "OK")

def log_erro(msg):
    log(f"✗ {msg}", "ERRO")

def log_aviso(msg):
    log(f"! {msg}", "AVISO")

# ============================================================================
# HISTÓRICO
# ============================================================================

def carregar_historico():
    global ARQUIVOS_PROCESSADOS
    try:
        if os.path.exists(ARQUIVO_HISTORICO):
            with open(ARQUIVO_HISTORICO, 'r') as f:
                ARQUIVOS_PROCESSADOS = set(json.load(f))
                log(f"Histórico carregado: {len(ARQUIVOS_PROCESSADOS)} arquivos")
    except:
        ARQUIVOS_PROCESSADOS = set()

def salvar_historico():
    try:
        with open(ARQUIVO_HISTORICO, 'w') as f:
            json.dump(list(ARQUIVOS_PROCESSADOS), f)
    except:
        pass

# ============================================================================
# API BITRIX24
# ============================================================================

def bitrix_request(method, params=None):
    url = f"{BITRIX_WEBHOOK}{method}"
    try:
        if params:
            response = requests.post(url, json=params, timeout=60)
        else:
            response = requests.get(url, timeout=60)
        data = response.json()
        if 'error' in data:
            log_erro(f"API: {data.get('error_description', data['error'])}")
            return None
        return data.get('result', data)
    except Exception as e:
        log_erro(f"Conexão: {e}")
        return None

def listar_subpastas(folder_id):
    todas_pastas = []
    start = 0
    while True:
        result = bitrix_request("disk.folder.getchildren", {
            "id": folder_id,
            "filter": {"TYPE": "folder"},
            "start": start
        })
        if not result:
            break
        todas_pastas.extend(result)
        if len(result) < 50:
            break
        start += 50
    return todas_pastas

def listar_arquivos(folder_id):
    todos_arquivos = []
    start = 0
    while True:
        result = bitrix_request("disk.folder.getchildren", {
            "id": folder_id,
            "filter": {"TYPE": "file"},
            "start": start
        })
        if not result:
            break
        todos_arquivos.extend(result)
        if len(result) < 50:
            break
        start += 50
    return todos_arquivos

def baixar_arquivo(file_id, destino):
    result = bitrix_request("disk.file.get", {"id": file_id})
    if not result:
        return False
    download_url = result.get('DOWNLOAD_URL')
    if not download_url:
        return False
    try:
        response = requests.get(download_url, timeout=120)
        with open(destino, 'wb') as f:
            f.write(response.content)
        return True
    except:
        return False

def upload_arquivo(folder_id, caminho_arquivo, nome_arquivo):
    try:
        if not os.path.exists(caminho_arquivo):
            return None
        
        url = f"{BITRIX_WEBHOOK}disk.folder.uploadfile"
        data = {
            'id': folder_id,
            'data': json.dumps({'NAME': nome_arquivo}),
            'generateUniqueName': 'true'
        }
        
        response = requests.post(url, data=data, timeout=60)
        result = response.json()
        
        if 'result' in result and 'uploadUrl' in result.get('result', {}):
            upload_url = result['result']['uploadUrl']
            
            with open(caminho_arquivo, 'rb') as f:
                files = {'file': (nome_arquivo, f, 'application/pdf')}
                response2 = requests.post(upload_url, files=files, timeout=120)
                result2 = response2.json()
                
                if 'error' in result2:
                    return None
                return result2.get('result', {}).get('ID')
        
        elif 'result' in result and 'ID' in result.get('result', {}):
            return result['result']['ID']
        
        return None
    except:
        return None

def criar_pasta(parent_folder_id, nome_pasta):
    result = bitrix_request("disk.folder.addsubfolder", {
        "id": parent_folder_id,
        "data": {"NAME": nome_pasta}
    })
    if result:
        return result.get('ID')
    return None

def mover_arquivo(file_id, target_folder_id):
    result = bitrix_request("disk.file.moveto", {
        "id": file_id,
        "targetFolderId": target_folder_id
    })
    return result is not None

def encontrar_ou_criar_pasta(parent_id, nome_pasta):
    subpastas = listar_subpastas(parent_id)
    for pasta in subpastas:
        if pasta.get('NAME') == nome_pasta:
            return pasta.get('ID')
    return criar_pasta(parent_id, nome_pasta)

# ============================================================================
# EXTRAÇÃO DE TEXTO
# ============================================================================

def extrair_texto_pdf_nativo(caminho_pdf):
    textos = []
    try:
        with pdfplumber.open(caminho_pdf) as pdf:
            for pagina in pdf.pages:
                texto = pagina.extract_text()
                textos.append(texto if texto else "")
    except:
        pass
    return textos

def extrair_texto_pdf_ocr(caminho_pdf):
    if not OCR_DISPONIVEL:
        return []
    textos = []
    try:
        imagens = convert_from_path(caminho_pdf, dpi=300)
        for imagem in imagens:
            try:
                texto = pytesseract.image_to_string(imagem, lang='por')
                textos.append(texto if texto else "")
            except:
                textos.append("")
    except:
        pass
    return textos

def extrair_texto_inteligente(caminho_pdf):
    textos_nativos = extrair_texto_pdf_nativo(caminho_pdf)
    tem_texto = any(len(t.strip()) > 50 for t in textos_nativos if t)
    
    if tem_texto:
        return textos_nativos, "NATIVO"
    
    if OCR_DISPONIVEL:
        textos_ocr = extrair_texto_pdf_ocr(caminho_pdf)
        return textos_ocr, "OCR"
    
    return textos_nativos, "NATIVO"

# ============================================================================
# EXTRAÇÃO DE DADOS
# ============================================================================

def extrair_dados_pagina(texto):
    dados = {"data": None, "fornecedor": None, "valor": None, "pagador": None}
    
    if not texto:
        return dados
    
    # DATA
    padroes_data = [
        r'Data/Hora da transação:?\s*(\d{2}/\d{2}/\d{4})',
        r'Data/Hora da transacao:?\s*(\d{2}/\d{2}/\d{4})',
        r'Data da Transação:?\s*(\d{2}/\d{2}/\d{4})',
        r'Data da Transacao:?\s*\n?\s*(\d{2}/\d{2}/\d{4})',
        r'Data do pagamento:?\s*\n?\s*(\d{2}/\d{2}/\d{4})',
        r'Data de Pagamento:?\s*\n?\s*(\d{2}/\d{2}/\d{4})',
        r'Data de pagamento[\s\n]*(\d{2}/\d{2}/\d{4})',
        r'Data:?\s*\n?\s*(\d{2}/\d{2}/\d{4})',
    ]
    for p in padroes_data:
        m = re.search(p, texto, re.IGNORECASE)
        if m:
            dados["data"] = m.group(1).replace('/', '')
            break
    
    # VALOR
    padroes_valor = [
        r'Valor total pago:?\s*R\$\s*([\d.,]+)',
        r'Valor total a pagar:?\s*R\$\s*([\d.,]+)',
        r'Valor total a cobrar:?\s*\n?\s*R\$\s*([\d.,]+)',
        r'Valor:?\s*\n?\s*R\$\s*([\d.,]+)',
        r'Valor total a cobrar[\s\S]*?[\-R\$\s]*([\d]{1,3}(?:[.,]\d{3})*(?:[.,]\d{2}))',
        r'Valor total a pagar[\s\S]*?[\-R\$\s]*([\d]{1,3}(?:[.,]\d{3})*(?:[.,]\d{2}))',
        r'Valor:?\s*\n?\s*[\-R\$\s]*([\d]{1,3}(?:[.,]\d{3})*(?:[.,]\d{2}))',
    ]
    for p in padroes_valor:
        m = re.search(p, texto, re.IGNORECASE)
        if m:
            valor = m.group(1).strip()
            valor = re.sub(r'^[\-\s]+', '', valor)
            if valor and len(valor) >= 3:
                dados["valor"] = valor
                break
    
    # FORNECEDOR - Santander detalhado
    m_inicio = re.search(r'Dados do Beneficiário Original', texto, re.IGNORECASE)
    m_fim = re.search(r'Dados do Pagador', texto, re.IGNORECASE)
    
    if m_inicio and m_fim:
        secao = texto[m_inicio.end():m_fim.start()]
        m_razao = re.search(r'Razão Social:\s*(.+?)(?=Nome Fantasia|CNPJ|$)', secao, re.IGNORECASE | re.DOTALL)
        if m_razao:
            fornecedor = ' '.join(m_razao.group(1).split())
            if 'Razão Social' in fornecedor:
                fornecedor = fornecedor.split('Razão Social')[0].strip()
            fornecedor = re.sub(r'[\s:]+$', '', fornecedor)
            if len(fornecedor) > 3:
                dados["fornecedor"] = fornecedor
    
    # FORNECEDOR - Empresa
    if not dados["fornecedor"]:
        m = re.search(r'Empresa:?\s*\n?\s*([A-Z][A-Za-z0-9\s.,&\'-]+?)(?=\n\n|Convenio|Codigo|Cliente|$)', texto, re.IGNORECASE)
        if m:
            fornecedor = ' '.join(m.group(1).split())
            if len(fornecedor) > 2:
                dados["fornecedor"] = fornecedor
    
    # FORNECEDOR - Beneficiário
    if not dados["fornecedor"]:
        m = re.search(r'Beneficiário:?\s*([A-Z][A-Z0-9\s.,&\'-]+?)(?=\n|Data|Valor|$)', texto, re.IGNORECASE)
        if m:
            fornecedor = ' '.join(m.group(1).split())
            if len(fornecedor) > 2:
                dados["fornecedor"] = fornecedor
    
    # FORNECEDOR - Favorecido
    if not dados["fornecedor"]:
        m = re.search(r'Favorecido:?\s*\n?\s*([A-Z][A-Za-z0-9\s.,&\'-]+?)(?=\n|Data|Valor|CPF|CNPJ|$)', texto, re.IGNORECASE)
        if m:
            fornecedor = ' '.join(m.group(1).split())
            if len(fornecedor) > 2:
                dados["fornecedor"] = fornecedor
    
    # FORNECEDOR - Razão Social
    if not dados["fornecedor"]:
        m = re.search(r'(?:Nome|Razão Social):?\s*\n?\s*([A-Z][A-Za-z0-9\s.,&\'-]+?)(?=\n|CPF|CNPJ|Agência|$)', texto, re.IGNORECASE)
        if m:
            fornecedor = ' '.join(m.group(1).split())
            if len(fornecedor) > 2:
                dados["fornecedor"] = fornecedor
    
    # PAGADOR - Santander
    m_pagador = re.search(r'Dados do Pagador Efetivo', texto, re.IGNORECASE)
    m_pagamento = re.search(r'Dados do Pagamento', texto, re.IGNORECASE)
    
    if m_pagador and m_pagamento:
        secao = texto[m_pagador.end():m_pagamento.start()]
        m_simples = re.search(
            r'Razão Social:\s*([A-Z][A-Za-z0-9\s.,&\'-]+?)(?=\s+(?:Dados|Data|Valor|CNPJ|$))',
            secao, re.IGNORECASE
        )
        if m_simples:
            dados["pagador"] = ' '.join(m_simples.group(1).split())
    
    # PAGADOR - Cliente pagador
    if not dados["pagador"]:
        m = re.search(r'Cliente pagador:?\s*\n?\s*([A-Z][A-Za-z0-9\s.,&\'-]+?)(?=\n|Valor|$)', texto, re.IGNORECASE)
        if m:
            dados["pagador"] = ' '.join(m.group(1).split())
    
    if not dados["pagador"]:
        dados["pagador"] = "DISTRI LUB RP"
    
    return dados

def limpar_nome(texto):
    if not texto:
        return "DESCONHECIDO"
    texto = re.sub(r'[<>:"/\\|?*]', '', texto)
    texto = re.sub(r'\s+', ' ', texto.strip())
    if len(texto) > 40:
        texto = texto[:40].rsplit(' ', 1)[0]
    return texto if texto else "DESCONHECIDO"

# ============================================================================
# PROCESSAMENTO
# ============================================================================

def arquivo_ja_processado(nome_arquivo, file_id):
    if re.match(r'^\d{8}\s-\s', nome_arquivo):
        return True
    if nome_arquivo.startswith("SEM_DATA"):
        return True
    if str(file_id) in ARQUIVOS_PROCESSADOS:
        return True
    return False

def processar_arquivo(file_info, pasta_comprovantes_id):
    file_id = file_info.get('ID')
    nome_original = file_info.get('NAME', '')
    
    log(f"Processando: {nome_original}")
    
    os.makedirs(PASTA_TEMP, exist_ok=True)
    caminho_local = os.path.join(PASTA_TEMP, nome_original)
    
    if not baixar_arquivo(file_id, caminho_local):
        log_erro("Falha no download")
        return False
    
    try:
        textos, metodo = extrair_texto_inteligente(caminho_local)
        
        if not textos or not any(textos):
            log_erro("Não foi possível extrair texto")
            return False
        
        leitor = PdfReader(caminho_local)
        total_paginas = len(leitor.pages)
        arquivos_criados = 0
        
        for i in range(min(total_paginas, len(textos))):
            texto = textos[i]
            
            if not texto or len(texto.strip()) < 30:
                continue
            
            dados = extrair_dados_pagina(texto)
            
            data = dados["data"]
            forn = dados["fornecedor"]
            val = dados["valor"]
            pag = dados["pagador"]
            
            if not data and not forn:
                continue
            
            data_str = data if data else "SEM_DATA"
            forn_str = limpar_nome(forn) if forn else "DESCONHECIDO"
            val_str = val if val else "0,00"
            pag_str = limpar_nome(pag) if pag else "DESCONHECIDO"
            
            novo_nome = f"{data_str} - {forn_str} - {val_str} - {pag_str}.pdf"
            caminho_pagina = os.path.join(PASTA_TEMP, novo_nome)
            
            escritor = PdfWriter()
            escritor.add_page(leitor.pages[i])
            
            with open(caminho_pagina, "wb") as f:
                escritor.write(f)
            
            novo_id = upload_arquivo(pasta_comprovantes_id, caminho_pagina, novo_nome)
            
            if novo_id:
                log_sucesso(f"{novo_nome}")
                arquivos_criados += 1
            else:
                log_erro(f"Upload falhou: {novo_nome}")
            
            if os.path.exists(caminho_pagina):
                os.remove(caminho_pagina)
        
        leitor = None
        
        if os.path.exists(caminho_local):
            os.remove(caminho_local)
        
        if arquivos_criados > 0:
            pasta_processados_id = encontrar_ou_criar_pasta(pasta_comprovantes_id, NOME_PASTA_ORIGINAIS)
            if pasta_processados_id:
                mover_arquivo(file_id, pasta_processados_id)
            
            ARQUIVOS_PROCESSADOS.add(str(file_id))
            salvar_historico()
            return True
        
        return False
        
    except Exception as e:
        log_erro(f"Exceção: {e}")
        return False

def processar_pasta_comprovantes(pasta_id, caminho=""):
    arquivos = listar_arquivos(pasta_id)
    
    pdfs = [a for a in arquivos if a.get('NAME', '').lower().endswith('.pdf')]
    pendentes = [a for a in pdfs if not arquivo_ja_processado(a.get('NAME', ''), a.get('ID'))]
    
    if pendentes:
        log(f"Encontrados {len(pendentes)} PDF(s) pendente(s) em {caminho}")
        for arquivo in pendentes:
            processar_arquivo(arquivo, pasta_id)

def varredura_completa():
    pastas_ano = listar_subpastas(PASTA_RAIZ_ID)
    
    if not pastas_ano:
        return
    
    for pasta_ano in pastas_ano:
        nome_ano = pasta_ano.get('NAME', '')
        ano_id = pasta_ano.get('ID')
        
        if not re.match(r'^\d{4}$', nome_ano):
            continue
        
        pastas_mes = listar_subpastas(ano_id)
        
        for pasta_mes in pastas_mes:
            nome_mes = pasta_mes.get('NAME', '')
            mes_id = pasta_mes.get('ID')
            
            if not re.match(r'^\d{6}$', nome_mes):
                continue
            
            subpastas = listar_subpastas(mes_id)
            
            for subpasta in subpastas:
                nome_subpasta = subpasta.get('NAME', '')
                if nome_subpasta in NOMES_PASTA_COMPROVANTES:
                    comprovantes_id = subpasta.get('ID')
                    processar_pasta_comprovantes(comprovantes_id, f"{nome_ano}/{nome_mes}")
                    break

# ============================================================================
# MAIN
# ============================================================================

def main():
    print("")
    print("=" * 60)
    print("  PROCESSADOR DE BOLETOS v3.1")
    print("  Cliente: Shopping do Lubrificante")
    print("=" * 60)
    print(f"  OCR: {'Disponível' if OCR_DISPONIVEL else 'Não disponível'}")
    print(f"  Intervalo: {INTERVALO_VARREDURA}s")
    print("=" * 60)
    print("")
    
    carregar_historico()
    os.makedirs(PASTA_TEMP, exist_ok=True)
    
    log("Iniciando monitoramento...")
    
    try:
        while True:
            varredura_completa()
            time.sleep(INTERVALO_VARREDURA)
            
    except KeyboardInterrupt:
        log("Encerrando...")
        salvar_historico()

if __name__ == "__main__":
    main()