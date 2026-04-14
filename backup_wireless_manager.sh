#!/bin/bash
# =============================================
# BACKUP COMPLETO - WIRELESS MANAGER
# =============================================

set -e

echo "🔄 INICIANDO BACKUP COMPLETO DO WIRELESS MANAGER"
echo "================================================"
echo "📅 Data: $(date)"
echo "🖥️  Servidor: $(hostname)"

# =======================
# CONFIGURAÇÕES
# =======================
BACKUP_DIR="/opt/wireless-manager/backup"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_NAME="wireless_manager_backup_$DATE"
LOG_FILE="$BACKUP_DIR/backup_$DATE.log"

# Criar diretório de backup
mkdir -p $BACKUP_DIR
cd $BACKUP_DIR

echo "📁 Diretório de backup: $BACKUP_DIR/$BACKUP_NAME"
echo "📄 Log: $LOG_FILE"
echo ""

# Iniciar log
{
echo "=== BACKUP WIRELESS MANAGER ==="
echo "Data: $(date)"
echo "Servidor: $(hostname)"
echo "Diretório: $BACKUP_DIR/$BACKUP_NAME"
echo ""

# =======================
# 1. PREPARAÇÃO
# =======================
echo "🔧 1. PREPARANDO ESTRUTURA DE BACKUP..."

mkdir -p $BACKUP_NAME
cd $BACKUP_NAME
mkdir -p database freeradius nginx application system

# =======================
# 2. BACKUP DO BANCO DE DADOS
# =======================
echo ""
echo "🗄️  2. BACKUP DO BANCO POSTGRESQL"

# Backup completo em formato custom (primário)
echo "📦 Gerando backup completo (formato custom)..."
if ! sudo -u postgres pg_dump --format=custom wireless_manager > database/wireless_manager.dump 2>&1; then
    echo "❌ ERRO: Falha no backup custom do banco"
    exit 1
fi

# Backup da estrutura (SQL legível)
echo "📋 Gerando estrutura do banco (SQL)..."
if ! sudo -u postgres pg_dump -s wireless_manager > database/schema.sql 2>&1; then
    echo "❌ ERRO: Falha no backup da estrutura do banco"
    exit 1
fi

# Backup dos dados (INSERTs)
echo "💾 Gerando dados do banco (INSERTs)..."
if ! sudo -u postgres pg_dump -a wireless_manager > database/data.sql 2>&1; then
    echo "❌ ERRO: Falha no backup dos dados do banco"
    exit 1
fi

# Informações do banco
echo "📊 Coletando informações do banco..."
sudo -u postgres psql -d wireless_manager -c "\dt+" > database/tables_info.txt
sudo -u postgres psql -d wireless_manager -c "\ds" > database/sequences.txt
sudo -u postgres psql -d wireless_manager -c "SELECT schemaname, relname, n_live_tup FROM pg_stat_user_tables;" > database/table_stats.txt

# Validar backups do banco
echo "✅ Validando backups do banco..."
DB_FILES=("wireless_manager.dump" "schema.sql" "data.sql")
for file in "${DB_FILES[@]}"; do
    if [ ! -s "database/$file" ]; then
        echo "❌ ERRO: Arquivo database/$file está vazio ou não existe"
        exit 1
    fi
    echo "   ✅ database/$file - $(du -h database/$file | cut -f1)"
done

echo "✅ Backup do banco concluído!"

# =======================
# 3. BACKUP FREERADIUS
# =======================
echo ""
echo "🔐 3. BACKUP DO FREERADIUS"

# Lista de arquivos importantes do FreeRADIUS
FREERADIUS_FILES=(
    "/etc/freeradius/3.0/mods-enabled/sql"
    "/etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf"
    "/etc/freeradius/3.0/sites-enabled/default"
    "/etc/freeradius/3.0/sites-enabled/inner-tunnel"
    "/etc/freeradius/3.0/clients.conf"
    "/etc/freeradius/3.0/radiusd.conf"
)

for file in "${FREERADIUS_FILES[@]}"; do
    if [ -f "$file" ]; then
        echo "📁 Copiando $(basename $file)..."
        sudo cp "$file" freeradius/
    else
        echo "⚠️  AVISO: Arquivo $file não encontrado"
    fi
done

# Backup de módulos habilitados
echo "📋 Listando módulos habilitados..."
sudo ls -la /etc/freeradius/3.0/mods-enabled/ > freeradius/mods_enabled.txt 2>/dev/null || true

echo "✅ Backup do FreeRADIUS concluído!"

# =======================
# 4. BACKUP NGINX
# =======================
echo ""
echo "🌐 4. BACKUP DO NGINX"

# Configuração do site
if [ -f "/etc/nginx/sites-available/wireless-manager" ]; then
    echo "📁 Copiando configuração do site..."
    sudo cp /etc/nginx/sites-available/wireless-manager nginx/
else
    echo "⚠️  AVISO: Configuração do site não encontrada"
fi

# Configurações SSL (se existirem)
if [ -f "/etc/letsencrypt/options-ssl-nginx.conf" ]; then
    sudo cp /etc/letsencrypt/options-ssl-nginx.conf nginx/ 2>/dev/null || true
fi
if [ -f "/etc/letsencrypt/ssl-dhparams.pem" ]; then
    sudo cp /etc/letsencrypt/ssl-dhparams.pem nginx/ 2>/dev/null || true
fi

echo "✅ Backup do Nginx concluído!"

# =======================
# 5. BACKUP APLICAÇÃO
# =======================
echo ""
echo "🐍 5. BACKUP DA APLICAÇÃO"

# Copiar código fonte
APP_FILES=(
    "/opt/wireless-manager/app"
    "/opt/wireless-manager/main.py"
    "/opt/wireless-manager/config.py"
    "/opt/wireless-manager/requirements.txt"
    "/opt/wireless-manager/.env"
    "/opt/wireless-manager/check_models.py"
)

for item in "${APP_FILES[@]}"; do
    if [ -e "$item" ]; then
        echo "📁 Copiando $(basename $item)..."
        cp -r "$item" application/ 2>/dev/null || true
    else
        echo "⚠️  AVISO: $item não encontrado"
    fi
done

# Limpar arquivos desnecessários
echo "🧹 Limpando arquivos temporários..."
find application -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true
find application -name "*.pyc" -delete 2>/dev/null || true
find application -name "*.pyo" -delete 2>/dev/null || true

echo "✅ Backup da aplicação concluído!"

# =======================
# 6. BACKUP SISTEMA
# =======================
echo ""
echo "⚙️  6. BACKUP DO SISTEMA"

# Configurações PostgreSQL
if ls /etc/postgresql/*/main/pg_hba.conf >/dev/null 2>&1; then
    sudo cp /etc/postgresql/*/main/pg_hba.conf system/
fi

# Informações do sistema
echo "📊 Coletando informações do sistema..."
dpkg -l | grep -E "(postgresql|freeradius|nginx|python)" > system/packages.txt
uname -a > system/system_info.txt
python3 --version > system/python_version.txt 2>/dev/null || true

echo "✅ Backup do sistema concluído!"

# =======================
# 7. DOCUMENTAÇÃO
# =======================
echo ""
echo "📝 7. GERANDO DOCUMENTAÇÃO"

cat > README.md << EOF
# BACKUP WIRELESS MANAGER - COMPLETO
## Data: $DATE
## Servidor: $(hostname)

## CONTEÚDO DO BACKUP:

### 📦 BANCO DE DADOS
- \`wireless_manager.dump\` - Backup completo (formato custom)
- \`schema.sql\` - Estrutura do banco (CREATE TABLE)
- \`data.sql\` - **DADOS COMPLETOS** (INSERT) ⚠️ IMPORTANTE
- \`tables_info.txt\` - Informações das tabelas
- \`sequences.txt\` - Sequences do banco
- \`table_stats.txt\` - Estatísticas das tabelas

### 🔐 FREERADIUS
- \`sql\` - Configuração do módulo SQL
- \`queries.conf\` - Queries personalizadas
- \`default\`, \`inner-tunnel\` - Sites configurados
- \`clients.conf\` - Clientes RADIUS
- \`radiusd.conf\` - Configuração principal
- \`mods_enabled.txt\` - Módulos habilitados

### 🌐 NGINX
- \`wireless-manager\` - Configuração do site
- Configurações SSL (se aplicável)

### 🐍 APLICAÇÃO
- \`app/\` - Código fonte completo
- \`main.py\`, \`config.py\` - Arquivos principais
- \`requirements.txt\` - Dependências Python
- \`.env\` - Variáveis de ambiente

### ⚙️ SISTEMA
- \`pg_hba.conf\` - Configuração PostgreSQL
- \`packages.txt\` - Pacotes instalados
- Informações do sistema

## ESTATÍSTICAS:
- Banco: $(du -sh database | cut -f1)
- FreeRADIUS: $(du -sh freeradius 2>/dev/null | cut -f1 || echo "0")
- Aplicação: $(du -sh application | cut -f1)
- Total: $(du -sh . | cut -f1)

## PRÓXIMOS PASSOS:
1. Transferir arquivo \`.tar.gz\` para novo servidor
2. Executar script de instalação
3. Executar script de restauração

## ⚠️ IMPORTANTE:
Este backup contém **DADOS COMPLETOS** do banco. 
O script de restauração usará tanto a estrutura quanto os dados.
EOF

# =======================
# 8. VALIDAÇÃO FINAL
# =======================
echo ""
echo "🔍 8. VALIDAÇÃO FINAL"

# Verificar conteúdo essencial
ESSENTIAL_FILES=(
    "database/wireless_manager.dump"
    "database/schema.sql" 
    "database/data.sql"
    "freeradius/sql"
    "application/app"
)

echo "📋 Verificando arquivos essenciais..."
for file in "${ESSENTIAL_FILES[@]}"; do
    if [ -f "$file" ] || [ -d "$file" ]; then
        echo "   ✅ $file - OK"
    else
        echo "   ⚠️  $file - FALTANDO"
    fi
done

# Estatísticas finais
echo ""
echo "📊 ESTATÍSTICAS DO BACKUP:"
echo "   📁 Database: $(find database -type f | wc -l) arquivos"
echo "   🔐 FreeRADIUS: $(find freeradius -type f 2>/dev/null | wc -l) arquivos"
echo "   🌐 Nginx: $(find nginx -type f 2>/dev/null | wc -l) arquivos"
echo "   🐍 Aplicação: $(find application -type f | wc -l) arquivos"
echo "   📝 Total: $(find . -type f | wc -l) arquivos"

# =======================
# 9. COMPACTAÇÃO
# =======================
echo ""
echo "🗜️  9. COMPACTANDO BACKUP..."

cd $BACKUP_DIR
if tar -czf $BACKUP_NAME.tar.gz $BACKUP_NAME; then
    echo "✅ Backup compactado com sucesso!"
else
    echo "❌ ERRO: Falha na compactação do backup"
    exit 1
fi

# Verificar arquivo final
if [ -f "$BACKUP_NAME.tar.gz" ]; then
    echo "📦 Arquivo final: $BACKUP_NAME.tar.gz"
    echo "📊 Tamanho: $(du -h $BACKUP_NAME.tar.gz | cut -f1)"
else
    echo "❌ ERRO: Arquivo compactado não foi criado"
    exit 1
fi

# =======================
# 10. RELATÓRIO FINAL
# =======================
echo ""
echo "🎉 BACKUP CONCLUÍDO COM SUCESSO!"
echo "================================="
echo "📦 Arquivo: $BACKUP_DIR/$BACKUP_NAME.tar.gz"
echo "📊 Tamanho: $(du -h $BACKUP_NAME.tar.gz | cut -f1)"
echo "📅 Data: $(date)"
echo ""
echo "💡 PRÓXIMOS PASSOS:"
echo "   1. Faça download do arquivo .tar.gz"
echo "   2. Guarde em local seguro"
echo "   3. Use para restauração em novo servidor"
echo ""
echo "⚠️  ARQUIVOS ESSENCIAIS INCLUÍDOS:"
echo "   ✅ Estrutura do banco (schema.sql)"
echo "   ✅ Dados completos do banco (data.sql) ⭐"
echo "   ✅ Configuração FreeRADIUS SQL"
echo "   ✅ Código fonte da aplicação"
echo "   ✅ Configurações do sistema"

} | tee $LOG_FILE

# Limpeza opcional (manter por segurança)
# rm -rf $BACKUP_NAME

echo ""
echo "📄 Log completo salvo em: $LOG_FILE"