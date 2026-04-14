#!/usr/bin/env python3
import psycopg2
import sys

def check_table_structure(table_name):
    """Verifica a estrutura real de uma tabela no banco"""
    conn = psycopg2.connect('postgresql://wireless_user:T3id2k22@localhost/wireless_manager')
    cur = conn.cursor()
    
    cur.execute('''
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns 
        WHERE table_name = %s 
        ORDER BY ordinal_position
    ''', (table_name,))
    
    columns = cur.fetchall()
    conn.close()
    
    print(f'\n=== TABELA: {table_name.upper()} ===')
    print(f'Colunas encontradas: {len(columns)}')
    for col in columns:
        print(f'  - {col[0]} ({col[1]}) - Nullable: {col[2]} - Default: {col[3]}')
    
    return [col[0] for col in columns]

# Verificar todas as tabelas principais
tables = ['admin_users', 'roles', 'schools', 'user_schools', 'wifi_users', 'wifi_tokens']

print("🔍 VERIFICAÇÃO COMPLETA DO BANCO DE DADOS")
print("=" * 50)

for table in tables:
    check_table_structure(table)

print(f"\n✅ Verificação concluída para {len(tables)} tabelas")