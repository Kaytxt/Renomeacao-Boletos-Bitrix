"""
Navega a partir da pasta Shopping do Lubrificante
"""
import requests

BITRIX_WEBHOOK = "https://azenhaconsultoria.bitrix24.com.br/rest/1909/6sgu5eef9t9i4nv0/"

# ID que você já tem
SHOPPING_ID = 267661

def listar_subpastas(folder_id):
    url = f"{BITRIX_WEBHOOK}disk.folder.getchildren"
    response = requests.post(url, json={"id": folder_id, "filter": {"TYPE": "folder"}}, timeout=30)
    data = response.json()
    if 'error' in data:
        print(f"ERRO: {data.get('error_description', data['error'])}")
        return []
    return data.get('result', [])

print("="*60)
print("NAVEGANDO: Shopping do Lubrificante (ID: 267661)")
print("="*60)

pastas_nivel1 = listar_subpastas(SHOPPING_ID)
print("\nPastas na raiz:")
for p in pastas_nivel1:
    print(f"   📁 {p.get('NAME')} (ID: {p.get('ID')})")

# Procura Portal do Cliente
portal_id = None
for p in pastas_nivel1:
    if 'Portal' in p.get('NAME', ''):
        portal_id = p.get('ID')
        print(f"\n✅ Portal do Cliente encontrado: ID {portal_id}")
        break

if portal_id:
    print("\n" + "-"*60)
    print(f"Pastas em 'Portal do Cliente':")
    pastas_portal = listar_subpastas(portal_id)
    for p in pastas_portal:
        print(f"   📁 {p.get('NAME')} (ID: {p.get('ID')})")
    
    # Procura Boletos
    for p in pastas_portal:
        nome = p.get('NAME', '')
        if 'Boletos' in nome or 'Comprovantes' in nome:
            boletos_id = p.get('ID')
            print(f"\n" + "="*60)
            print(f"✅ ENCONTRADO!")
            print(f"   Pasta: {nome}")
            print(f"   ID: {boletos_id}")
            print(f"\n   >>> PASTA_RAIZ_ID = {boletos_id} <<<")
            print("="*60)
            
            # Verifica estrutura
            print(f"\nVerificando estrutura (anos/meses)...")
            anos = listar_subpastas(boletos_id)
            for ano in anos:
                print(f"   📁 {ano.get('NAME')} (ID: {ano.get('ID')})")
                
                # Mostra meses dentro do ano
                meses = listar_subpastas(ano.get('ID'))
                for mes in meses[:3]:
                    print(f"      📁 {mes.get('NAME')} (ID: {mes.get('ID')})")
                if len(meses) > 3:
                    print(f"      ... e mais {len(meses)-3} pastas")
            break
else:
    print("\n❌ Portal do Cliente não encontrado")
    print("Verifique os nomes das pastas acima")