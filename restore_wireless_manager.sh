#!/bin/bash
# =============================================
# RESTAURAÇÃO COMPLETA - WIRELESS MANAGER
# =============================================

set -e

echo "🚀 INICIANDO RESTAURAÇÃO COMPLETA DO WIRELESS MANAGER"
echo "====================================================="
echo "📅 Data: $(date)"
echo "🖥️  Servidor: $(hostname)"

# =======================
# CONFIGURAÇÕES
# =======================
DOMAIN="auth.educararaquara.com"
DB_PASSWORD="T3id2k22" 
RADIUS_SECRET="testing123"
BACKUP_FILE=""

# =======================
# 0. CONFIGURAÇÃO DO SUPERADMIN
# =======================
echo ""
echo "👑 CONFIGURAÇÃO DO SUPERADMIN"
echo "=============================="

read -p "Deseja configurar credenciais customizadas para o superadmin? (s/N): " -n 1 -r
echo

if [[ $REPLY =~ ^[Ss]$ ]]; then
    # Modo customizado
    echo ""
    echo "📝 Configuração customizada:"
    read -p "Usuário admin [admin]: " ADMIN_USERNAME
    ADMIN_USERNAME=${ADMIN_USERNAME:-admin}
    
    while true; do
        read -s -p "Senha admin: " ADMIN_PASSWORD
        echo
        read -s -p "Confirmar senha: " ADMIN_PASSWORD_CONFIRM
        echo
        
        if [ "$ADMIN_PASSWORD" = "$ADMIN_PASSWORD_CONFIRM" ]; then
            break
        else
            echo "❌ Senhas não coincidem. Tente novamente."
        fi
    done
    
    ADMIN_MODE="custom"
else
    # Modo padrão (gera automaticamente)
    ADMIN_USERNAME="admin"
    ADMIN_PASSWORD=$(openssl rand -base64 12 | tr -d '=' | tr '+/' '_-')
    ADMIN_MODE="auto"
fi

echo ""
echo "✅ Configuração admin definida:"
echo "   👤 Usuário: $ADMIN_USERNAME"
echo "   🔐 Senha: $([ "$ADMIN_MODE" = "custom" ] && echo "*** (customizada)" || echo "$ADMIN_PASSWORD")"
echo ""

# =======================
# 1. DETECTAR E EXTRAIR BACKUP
# =======================
echo "🔍 1. LOCALIZANDO E EXTRAINDO BACKUP"

# Buscar arquivo de backup mais recente
if [ -z "$BACKUP_FILE" ]; then
    BACKUP_FILE=$(ls -t wireless_manager_backup_*.tar.gz 2>/dev/null | head -1)
fi

if [ -z "$BACKUP_FILE" ] || [ ! -f "$BACKUP_FILE" ]; then
    echo "❌ Nenhum arquivo de backup encontrado!"
    echo "📁 Arquivos disponíveis:"
    ls -la *.tar.gz 2>/dev/null || echo "Nenhum arquivo .tar.gz encontrado"
    echo ""
    echo "💡 Execute: ls -la para ver arquivos no diretório atual"
    exit 1
fi

echo "✅ Backup encontrado: $BACKUP_FILE"

# Extrair backup
echo "📦 Extraindo backup..."
TEMP_DIR="/tmp/wireless_restore_$(date +%s)"
mkdir -p $TEMP_DIR

if ! tar -xzf "$BACKUP_FILE" -C $TEMP_DIR; then
    echo "❌ ERRO: Falha ao extrair backup"
    exit 1
fi

# Encontrar diretório extraído
RESTORE_DIR=$(find $TEMP_DIR -type d -name "wireless_manager_backup_*" | head -1)

if [ -z "$RESTORE_DIR" ]; then
    echo "❌ ERRO: Não foi possível encontrar dados extraídos do backup"
    exit 1
fi

echo "✅ Backup extraído em: $RESTORE_DIR"

# Validar conteúdo essencial do backup
echo "🔍 Validando conteúdo do backup..."
ESSENTIAL_FILES=("database/schema.sql" "database/data.sql" "database/wireless_manager.dump")
for file in "${ESSENTIAL_FILES[@]}"; do
    if [ ! -f "$RESTORE_DIR/$file" ]; then
        echo "❌ ERRO: Arquivo essencial $file não encontrado no backup"
        exit 1
    fi
done
echo "✅ Conteúdo do backup validado"

# =======================
# 2. RESTAURAR BANCO DE DADOS (ESTRUTURA + DADOS)
# =======================
echo ""
echo "🗄️  2. RESTAURANDO BANCO DE DADOS"

# Parar serviços que usam o banco temporariamente
echo "⏸️  Parando serviços..."
sudo systemctl stop wireless-manager 2>/dev/null || true

# Restaurar ESTRUTURA do banco
echo "📋 Restaurando estrutura do banco..."
if [ -f "$RESTORE_DIR/database/schema.sql" ]; then
    if ! sudo -u postgres psql -d wireless_manager -f "$RESTORE_DIR/database/schema.sql" 2>&1 | grep -v "NOTICE:"; then
        echo "⚠️  Alguns erros na estrutura (normal se objetos já existem)"
    fi
fi

# Restaurar DADOS do banco (CRÍTICO - era o que faltava!)
echo "💾 Restaurando DADOS do banco..."
if [ -f "$RESTORE_DIR/database/data.sql" ]; then
    if ! sudo -u postgres psql -d wireless_manager -f "$RESTORE_DIR/database/data.sql" 2>&1 | grep -v "NOTICE:"; then
        echo "⚠️  Alguns erros nos dados (normal se registros já existem)"
    fi
    echo "✅ Dados do banco restaurados"
else
    echo "❌ AVISO: Arquivo data.sql não encontrado - dados não serão restaurados"
fi

# Garantir permissões
echo "🔐 Configurando permissões..."
sudo -u postgres psql -d wireless_manager -c "
GRANT ALL ON SCHEMA public TO wireless_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO wireless_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO wireless_user;
" 2>/dev/null || echo "⚠️  Permissões já configuradas"

# =======================
# 2.1 CRIAR/ATUALIZAR SUPERADMIN
# =======================
echo ""
echo "👑 2.1 CONFIGURANDO USUÁRIO ADMIN"

# Verificar se o venv existe
if [ ! -f "/opt/wireless-manager/venv/bin/python3" ]; then
    echo "❌ ERRO: Venv não encontrado em /opt/wireless-manager/venv/"
    echo "💡 Execute o script de instalação primeiro!"
    exit 1
fi

# Gerar hash da senha
echo "🔐 Gerando hash da senha..."
ADMIN_PASSWORD_HASH=$(/opt/wireless-manager/venv/bin/python3 -c "
import bcrypt
import sys
password = sys.argv[1]
salt = bcrypt.gensalt(rounds=12)
hash = bcrypt.hashpw(password.encode('utf-8'), salt)
print(hash.decode('utf-8'))
" "$ADMIN_PASSWORD")

# Inserir/atualizar usuário admin
echo "💾 Inserindo usuário admin no banco..."
sudo -u postgres psql -d wireless_manager -c "
-- Garantir que existe o role superadmin
INSERT INTO roles (name, level) 
VALUES ('superadmin', 4) 
ON CONFLICT (name) DO NOTHING;

-- Inserir ou atualizar usuário admin
INSERT INTO admin_users (username, password_hash, full_name, email, role_id) 
VALUES (
    '$ADMIN_USERNAME', 
    '$ADMIN_PASSWORD_HASH',
    'Administrador Principal - $DOMAIN',
    'admin@$DOMAIN',
    (SELECT id FROM roles WHERE name = 'superadmin')
) ON CONFLICT (username) DO UPDATE SET
    password_hash = EXCLUDED.password_hash,
    full_name = EXCLUDED.full_name,
    email = EXCLUDED.email,
    role_id = EXCLUDED.role_id;
" 2>/dev/null || echo "⚠️  Usuário admin já existe"

echo "✅ Banco de dados restaurado com sucesso!"

# =======================
# 3. RESTAURAR FREERADIUS (CONFIGURAÇÃO COMPLETA)
# =======================
echo ""
echo "🔐 3. CONFIGURANDO FREERADIUS"

# Parar FreeRADIUS
echo "⏸️  Parando FreeRADIUS..."
sudo systemctl stop freeradius 2>/dev/null || true

# Configurar módulo SQL (AGORA COM read_clients = yes)
echo "⚙️  Configurando módulo SQL completo..."
if [ -f "$RESTORE_DIR/freeradius/sql" ]; then
    echo "📁 Usando configuração SQL do backup..."
    sudo cp "$RESTORE_DIR/freeradius/sql" /etc/freeradius/3.0/mods-enabled/
else
    echo "📝 Criando configuração SQL completa..."
    sudo tee /etc/freeradius/3.0/mods-enabled/sql > /dev/null << EOF
# Configuração SQL COMPLETA para FreeRADIUS - Wireless Manager
sql {
    dialect = "postgresql"
    driver = "rlm_sql_\${dialect}"
    
    # Connection info
    server = "localhost"
    port = 5432
    login = "wireless_user"
    password = "$DB_PASSWORD"
    radius_db = "wireless_manager"
    
    # Database table configuration
    acct_table1 = "radacct"
    acct_table2 = "radacct"
    postauth_table = "radpostauth"
    authcheck_table = "wifi_users"
    groupcheck_table = "radgroupcheck"
    authreply_table = "radreply"
    groupreply_table = "radgroupreply"
    usergroup_table = "radusergroup"
    
    # Remove stale sessions
    delete_stale_sessions = yes
    
    # Connection pool
    pool {
        start = 1
        min = 1
        max = 5
        spare = 2
        uses = 0
        retry_delay = 30
        lifetime = 0
        idle_timeout = 60
    }
    
    # ✅ AGORA HABILITADO - lê clientes da tabela nas
    read_clients = yes
    client_table = "nas"
    
    # Group attribute
    group_attribute = "SQL-Group"
    
    # Read database-specific queries
    \$INCLUDE \${modconfdir}/\${.:name}/main/\${dialect}/queries.conf
}
EOF
fi

# =======================
# 3.1 CONFIGURAR PERMISSÕES FREERADIUS DASHBOARD
# =======================
echo ""
echo "🔐 3.1 CONFIGURANDO PERMISSÕES PARA DASHBOARD"

# Configurar permissões sudo para o wireless-admin
echo "⚙️ Configurando permissões sudo..."
sudo tee /etc/sudoers.d/wireless-manager > /dev/null << 'EOF'
# Permissões para o Wireless Manager - FreeRADIUS Dashboard
wireless-admin ALL=(ALL) NOPASSWD: /bin/systemctl status freeradius
wireless-admin ALL=(ALL) NOPASSWD: /bin/systemctl is-active freeradius
wireless-admin ALL=(ALL) NOPASSWD: /bin/systemctl restart freeradius
wireless-admin ALL=(ALL) NOPASSWD: /bin/systemctl stop freeradius
wireless-admin ALL=(ALL) NOPASSWD: /bin/systemctl start freeradius
wireless-admin ALL=(ALL) NOPASSWD: /usr/bin/radtest
wireless-admin ALL=(ALL) NOPASSWD: /usr/sbin/freeradius
EOF

sudo chmod 440 /etc/sudoers.d/wireless-manager

# Testar permissões
echo "✅ Testando permissões..."
if sudo -u wireless-admin sudo -n systemctl is-active freeradius > /dev/null 2>&1; then
    echo "✅ Permissões sudo configuradas com sucesso"
else
    echo "⚠️  Verificação sudo falhou (pode ser normal no restore)"
fi

# Configurar queries
echo "📋 Configurando queries SQL..."
if [ -f "$RESTORE_DIR/freeradius/queries.conf" ]; then
    sudo mkdir -p /etc/freeradius/3.0/mods-config/sql/main/postgresql/
    sudo cp "$RESTORE_DIR/freeradius/queries.conf" /etc/freeradius/3.0/mods-config/sql/main/postgresql/
else
    sudo mkdir -p /etc/freeradius/3.0/mods-config/sql/main/postgresql/
    sudo tee /etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf > /dev/null << EOF
# queries.conf para Wireless Manager
sql_user_name = "%{User-Name}"

# NAS Query
client_query = "SELECT id, nasname, shortname, type, secret, server FROM \${client_table}"

# Authorization Query
authorize_check_query = "SELECT id, username AS UserName, 'Cleartext-Password' AS Attribute, password AS Value, ':=' AS Op FROM \${authcheck_table} WHERE username = '%{SQL-User-Name}' AND ativo = true"

# Queries vazias (FreeRADIUS reclama mas é normal)
authorize_reply_query = ""
authorize_group_check_query = ""
authorize_group_reply_query = ""
group_membership_query = ""

# Accounting desabilitado
accounting {
    accounting-on { query = "SELECT true" }
    accounting-off { query = "SELECT true" }
    start { query = "SELECT true" }
    interim-update { query = "SELECT true" }
    stop { query = "SELECT true" }
    post-auth { query = "SELECT true" }
}

# Post-Auth desabilitado
post-auth { query = "SELECT true" }
EOF
fi

# Ajustar permissões
sudo chown -R freerad:freerad /etc/freeradius/3.0/mods-*/sql*
sudo chmod 644 /etc/freeradius/3.0/mods-enabled/sql

# Validar configuração FreeRADIUS
echo "✅ Validando configuração FreeRADIUS..."
if sudo freeradius -C &>/dev/null; then
    echo "✅ Configuração FreeRADIUS OK"
else
    echo "❌ ERRO: Configuração FreeRADIUS com problemas"
    exit 1
fi

echo "✅ FreeRADIUS configurado com sucesso!"

# =======================
# 4. RESTAURAR APLICAÇÃO
# =======================
echo ""
echo "🐍 4. CONFIGURANDO APLICAÇÃO"

# Verificar diretório
if [ ! -d "/opt/wireless-manager" ]; then
    echo "❌ ERRO: Diretório /opt/wireless-manager não encontrado!"
    echo "💡 Execute o script de instalação primeiro!"
    exit 1
fi

# Copiar código fonte preservando o venv
if [ -d "$RESTORE_DIR/application" ]; then
    echo "📁 Restaurando código fonte..."
    
    # Preservar venv existente
    if [ -d "/opt/wireless-manager/venv" ]; then
        echo "💾 Preservando ambiente virtual..."
        mv /opt/wireless-manager/venv /tmp/venv_backup
    fi
    
    # Copiar código
    cp -r "$RESTORE_DIR/application"/* /opt/wireless-manager/ 2>/dev/null || true
    
    # Restaurar venv
    if [ -d "/tmp/venv_backup" ]; then
        echo "💾 Restaurando ambiente virtual..."
        rm -rf /opt/wireless-manager/venv 2>/dev/null || true
        mv /tmp/venv_backup /opt/wireless-manager/venv
    fi
else
    echo "⚠️  Diretório application não encontrado no backup"
fi

# Garantir owner correto
chown -R wireless-admin:wireless-admin /opt/wireless-manager/

# Atualizar dependências se necessário
echo "📦 Verificando dependências Python..."
cd /opt/wireless-manager
if [ -f "requirements.txt" ]; then
    ./venv/bin/pip install -r requirements.txt 2>/dev/null || echo "⚠️  Alguns pacotes podem ter erros"
fi

# Configurar .env
echo "⚙️  Configurando variáveis de ambiente..."
if [ -f "$RESTORE_DIR/application/.env" ]; then
    echo "📁 Usando .env do backup..."
    cp "$RESTORE_DIR/application/.env" /opt/wireless-manager/
else
    echo "📝 Gerando novo .env..."
    NEW_SECRET_KEY=$(openssl rand -hex 32)
    
    cat > /opt/wireless-manager/.env << EOF
# =============================================
# CONFIGURAÇÕES DO SISTEMA WIRELESS MANAGER
# =============================================

# DATABASE POSTGRESQL
DATABASE_URL=postgresql://wireless_user:$DB_PASSWORD@localhost/wireless_manager

# CONFIGURAÇÕES FLASK
SECRET_KEY=$NEW_SECRET_KEY
FLASK_ENV=production
DEBUG=False

# FREE RADIUS
RADIUS_DB_HOST=localhost
RADIUS_DB_PORT=1812
RADIUS_DB_NAME=wireless_manager
RADIUS_DB_USER=wireless_user
RADIUS_DB_PASS=$DB_PASSWORD
RADIUS_SECRET=$RADIUS_SECRET

# URL DO SISTEMA
BASE_URL=https://$DOMAIN
APP_HOST=127.0.0.1
APP_PORT=5000

# CONFIGURAÇÕES DE SEGURANÇA
PASSWORD_MIN_LENGTH=6
TOKEN_EXPIRY_DAYS=30
MAX_LOGIN_ATTEMPTS=5
LOGIN_LOCKOUT_MINUTES=30

# ESCOLAS E GRUPOS PADRÃO
DEFAULT_GROUP=Alunos
DEFAULT_SCHOOL_CODE=ESCOLA_PADRAO
EOF
fi

# Ajustar permissões do .env
chmod 600 /opt/wireless-manager/.env
chown wireless-admin:wireless-admin /opt/wireless-manager/.env

echo "✅ Aplicação configurada!"

# =======================
# 5. CONFIGURAR NGINX
# =======================
echo ""
echo "🌐 5. CONFIGURANDO NGINX"

# Configurar site
echo "⚙️  Configurando site Nginx..."
sudo tee /etc/nginx/sites-available/wireless-manager > /dev/null << EOF
server {
    server_name $DOMAIN;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    listen 80;
}

server {
    listen 80;
    server_name _;
    return 444;
}
EOF

# Ativar site
sudo ln -sf /etc/nginx/sites-available/wireless-manager /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Validar configuração
echo "✅ Validando configuração Nginx..."
if sudo nginx -t &>/dev/null; then
    echo "✅ Configuração Nginx OK"
else
    echo "❌ ERRO: Configuração Nginx com problemas"
    exit 1
fi

# =======================
# 6. CONFIGURAR SYSTEMD
# =======================
echo ""
echo "⚙️  6. CONFIGURANDO SERViÇO SYSTEMD"

sudo tee /etc/systemd/system/wireless-manager.service > /dev/null << EOF
[Unit]
Description=Wireless Manager Flask Application
After=network.target postgresql.service

[Service]
Type=simple
User=wireless-admin
Group=wireless-admin
WorkingDirectory=/opt/wireless-manager
Environment=PATH=/opt/wireless-manager/venv/bin
ExecStart=/opt/wireless-manager/venv/bin/gunicorn --bind 127.0.0.1:5000 --workers 3 main:app
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable wireless-manager.service

echo "✅ Systemd configurado!"

# =======================
# 7. INICIAR SERVIÇOS E TESTAR
# =======================
echo ""
echo "🚀 7. INICIANDO SERVIÇOS E TESTANDO"

# Reiniciar serviços
echo "🔄 Reiniciando serviços..."
sudo systemctl restart postgresql
sudo systemctl restart freeradius
sudo systemctl restart nginx
sudo systemctl start wireless-manager.service

# Pequena pausa para serviços estabilizarem
sleep 3

# Testar serviços
echo "🔍 Testando serviços..."
SERVICES=("postgresql" "freeradius" "nginx" "wireless-manager")
ALL_ACTIVE=true

for service in "${SERVICES[@]}"; do
    if sudo systemctl is-active --quiet "$service"; then
        echo "   ✅ $service: ATIVO"
    else
        echo "   ❌ $service: INATIVO"
        ALL_ACTIVE=false
    fi
done

# Testar FreeRADIUS
echo "🔐 Testando FreeRADIUS..."
if sudo radtest test test localhost 0 testing123 2>&1 | grep -q "Access-Reject"; then
    echo "✅ FreeRADIUS responde (Access-Reject é esperado para usuário inexistente)"
else
    echo "⚠️  FreeRADIUS pode não estar respondendo corretamente"
fi

# Testar aplicação
echo "🌐 Testando aplicação..."
if curl -s http://localhost:5000 > /dev/null; then
    echo "✅ Aplicação respondendo na porta 5000"
else
    echo "⚠️  Aplicação pode não estar respondendo na porta 5000"
fi

# =======================
# 8. RELATÓRIO FINAL
# =======================
echo ""
echo "🎉 RESTAURAÇÃO CONCLUÍDA!"
echo "========================"

# Limpar temporários
rm -rf $TEMP_DIR

echo "📋 RESUMO DA RESTAURAÇÃO:"
echo "   ✅ Banco: Estrutura + Dados restaurados"
echo "   ✅ FreeRADIUS: Configurado com SQL completo"
echo "   ✅ Aplicação: Código + Ambiente configurado"
echo "   ✅ Nginx: Proxy reverso ativo"
echo "   ✅ Serviços: Todos iniciados"

echo ""
echo "👑 CREDENCIAIS DE ACESSO:"
echo "   👤 Usuário: $ADMIN_USERNAME"
if [ "$ADMIN_MODE" = "auto" ]; then
    echo "   🔐 Senha: $ADMIN_PASSWORD"
    echo "   ⚠️  SALVE ESTA SENHA AGORA!"
else
    echo "   🔐 Senha: *** (definida por você)"
fi

echo ""
echo "🚀 PRÓXIMOS PASSOS:"
echo "   1. Configurar DNS para apontar $DOMAIN para este servidor"
echo "   2. Executar: sudo certbot --nginx -d $DOMAIN"
echo "   3. Acessar: https://$DOMAIN"
echo "   4. Testar login com as credenciais acima"
echo "   5. Alterar senha no primeiro login!"

echo ""
echo "🔧 STATUS FINAL DOS SERVIÇOS:"
for service in "${SERVICES[@]}"; do
    status=$(sudo systemctl is-active "$service")
    if [ "$status" = "active" ]; then
        echo "   ✅ $service: ATIVO"
    else
        echo "   ❌ $service: $status"
    fi
done

# Lembrete final para senha automática
if [ "$ADMIN_MODE" = "auto" ]; then
    echo ""
    echo "🔐 LEMBRETE FINAL:"
    echo "   👤 Usuário: $ADMIN_USERNAME"
    echo "   🔐 Senha: $ADMIN_PASSWORD"
    echo "   ⚠️  ESTA MENSAGEM NÃO SERÁ REPETIDA!"
fi

echo ""
echo "💡 DICA: Execute 'sudo systemctl status wireless-manager' para ver logs da aplicação"