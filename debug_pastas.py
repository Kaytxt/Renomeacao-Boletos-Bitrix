"""
Teste específico - Verificar pasta 112025/0 - Comprovantes
"""
import requests

BITRIX_WEBHOOK = "https://azenhaconsultoria.bitrix24.com.br/rest/1909/6sgu5eef9t9i4nv0/"

# ID da pasta 112025/0 - Comprovantes
PASTA_112025_COMPROVANTES = 405559

def listar_tudo_paginado(folder_id):
    """Lista TODOS os arquivos COM PAGINAÇÃO"""
    todos = []
    start = 0
    
    while True:
        url = f"{BITRIX_WEBHOOK}disk.folder.getchildren"
        response = requests.post(url, json={"id": folder_id, "start": start}, timeout=60)
        data = response.json()
        result = data.get('result', [])
        
        if not result:
            break
        
        todos.extend(result)
        print(f"   Carregados: {len(todos)} itens...")
        
        # Se retornou menos de 50, acabou
        if len(result) < 50:
            break
        
        start += 50
    
    return todos

print("="*70)
print("VERIFICANDO PASTA 112025/0 - Comprovantes (ID: 405559)")
print("="*70)

print("\nCarregando todos os itens (com paginação)...")
itens = listar_tudo_paginado(PASTA_112025_COMPROVANTES)

print(f"\n✅ Total de itens carregados: {len(itens)}")

# Separa por tipo
pastas = []
pdfs = []
outros = []

for item in itens:
    nome = item.get('NAME', '')
    tipo = item.get('TYPE', '')
    item_id = item.get('ID')
    
    if tipo == 'folder':
        pastas.append((nome, item_id))
    elif nome.lower().endswith('.pdf'):
        pdfs.append((nome, item_id))
    else:
        outros.append((nome, item_id))

print(f"\nPastas: {len(pastas)}")
for nome, id in pastas:
    print(f"   📁 {nome} (ID: {id})")

print(f"\nPDFs: {len(pdfs)}")
for nome, id in pdfs:
    print(f"   📄 {nome} (ID: {id})")

print(f"\nOutros arquivos: {len(outros)}")
for nome, id in outros[:10]:
    print(f"   📄 {nome} (ID: {id})")
if len(outros) > 10:
    print(f"   ... e mais {len(outros)-10}")

# Procura especificamente por "Santander"
print("\n" + "="*70)
print("PROCURANDO ARQUIVOS COM 'Santander' NO NOME:")
print("="*70)

encontrados = [item for item in itens if 'santander' in item.get('NAME', '').lower()]
if encontrados:
    for item in encontrados:
        print(f"   ✅ {item.get('NAME')} (ID: {item.get('ID')}, Tipo: {item.get('TYPE')})")
else:
    print("   ❌ Nenhum arquivo com 'Santander' encontrado!")
    print("\n   Possíveis causas:")
    print("   1. A API do Bitrix ainda não sincronizou o arquivo")
    print("   2. O arquivo está em outra pasta")
    print("   Aguarde alguns segundos e tente novamente.")