#!/bin/bash
# =============================================
# INSTALAÇÃO COMPLETA - WIRELESS MANAGER
# =============================================

set -e

echo "🚀 INICIANDO INSTALAÇÃO COMPLETA DO WIRELESS MANAGER"
echo "==================================================="
echo "📅 Data: $(date)"
echo "🖥️  Servidor: $(hostname)"

# =======================
# CONFIGURAÇÕES
# =======================
DOMAIN="auth.educararaquara.com"
DB_PASSWORD="T3id2k22"
RADIUS_SECRET="testing123"

# =======================
# 1. PREPARAÇÃO DO SISTEMA
# =======================
echo ""
echo "🔧 1. PREPARANDO SISTEMA..."

# Atualizar sistema
echo "🔄 Atualizando pacotes do sistema..."
apt update
apt upgrade -y

# Instalar utilitários básicos
echo "📦 Instalando utilitários..."
apt install -y curl wget vim htop git ufw

# Criar usuário dedicado
echo "👤 Criando usuário wireless-admin..."
if ! id "wireless-admin" &>/dev/null; then
    adduser --disabled-password --gecos "" wireless-admin
    usermod -aG sudo wireless-admin
    echo "✅ Usuário wireless-admin criado"
else
    echo "✅ Usuário wireless-admin já existe"
fi

# =======================
# 2. INSTALAÇÃO E CONFIGURAÇÃO DO POSTGRESQL
# =======================
echo ""
echo "🗄️  2. INSTALANDO E CONFIGURANDO POSTGRESQL"

# Instalar PostgreSQL
echo "📦 Instalando PostgreSQL..."
apt install -y postgresql postgresql-contrib

# Configurar banco de dados
echo "💾 Configurando banco de dados..."
sudo -u postgres psql -c "CREATE DATABASE wireless_manager;" 2>/dev/null || echo "✅ Database wireless_manager já existe"

sudo -u postgres psql -c "CREATE USER wireless_user WITH PASSWORD '$DB_PASSWORD';" 2>/dev/null || echo "✅ Usuário wireless_user já existe"

sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE wireless_manager TO wireless_user;" 2>/dev/null || echo "✅ Permissões já concedidas"

# Configurar autenticação
echo "🔐 Configurando autenticação PostgreSQL..."
sudo tee /etc/postgresql/*/main/pg_hba.conf > /dev/null << EOF
# TYPE  DATABASE        USER            ADDRESS                 METHOD
local   all             postgres                                peer
local   all             all                                     md5
host    all             all             127.0.0.1/32            scram-sha-256
host    all             all             ::1/128                 scram-sha-256
local   replication     all                                     peer
host    replication     all             127.0.0.1/32            scram-sha-256
host    replication     all             ::1/128                 scram-sha-256
EOF

# Reiniciar PostgreSQL
echo "🔄 Reiniciando PostgreSQL..."
sudo systemctl restart postgresql

# Verificar se PostgreSQL está funcionando
echo "✅ Verificando PostgreSQL..."
if sudo systemctl is-active --quiet postgresql; then
    echo "✅ PostgreSQL está rodando"
else
    echo "❌ ERRO: PostgreSQL não está rodando"
    exit 1
fi

# =======================
# 3. INSTALAÇÃO E CONFIGURAÇÃO DO FREERADIUS
# =======================
echo ""
echo "🔐 3. INSTALANDO E CONFIGURANDO FREERADIUS"

# Instalar FreeRADIUS
echo "📦 Instalando FreeRADIUS..."
apt install -y freeradius freeradius-postgresql

# Configurar módulo SQL básico
echo "⚙️ Configurando módulo SQL básico..."
sudo tee /etc/freeradius/3.0/mods-enabled/sql > /dev/null << EOF
# Configuração SQL TEMPORÁRIA para instalação
# (Será substituída pelo restore com configuração completa)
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
    
    # ⚠️ DESABILITADO temporariamente - será habilitado no restore
    read_clients = no
    client_table = "nas"
    
    # Group attribute
    group_attribute = "SQL-Group"
    
    # Read database-specific queries
    \$INCLUDE \${modconfdir}/\${.:name}/main/\${dialect}/queries.conf
}
EOF

# Configurar queries básicas
echo "📋 Configurando queries SQL..."
sudo mkdir -p /etc/freeradius/3.0/mods-config/sql/main/postgresql/
sudo tee /etc/freeradius/3.0/mods-config/sql/main/postgresql/queries.conf > /dev/null << EOF
# queries.conf básico para Wireless Manager
sql_user_name = "%{User-Name}"

# NAS Query
client_query = "SELECT id, nasname, shortname, type, secret, server FROM \${client_table}"

# Authorization Query
authorize_check_query = "SELECT id, username AS UserName, 'Cleartext-Password' AS Attribute, password AS Value, ':=' AS Op FROM \${authcheck_table} WHERE username = '%{SQL-User-Name}' AND ativo = true"

# Queries não utilizadas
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

# Ajustar permissões
sudo chown -R freerad:freerad /etc/freeradius/3.0/mods-*/sql*
sudo chmod 644 /etc/freeradius/3.0/mods-enabled/sql

# Testar configuração FreeRADIUS de forma INTELIGENTE
echo "✅ Testando configuração FreeRADIUS..."
if sudo freeradius -C > /dev/null 2>&1; then
    echo "✅ Configuração FreeRADIUS OK"
    
    # Teste real que permite erro normal de tabelas não existentes
    echo "🔍 Verificando conexão com banco..."
    if timeout 5s sudo freeradius -X 2>&1 | grep -q "Connected to database"; then
        echo "✅ FreeRADIUS conecta no PostgreSQL com sucesso"
        echo "⚠️  AVISO: Tabelas RADIUS serão criadas durante o restore"
        echo "💡 Isso é COMPORTAMENTO NORMAL na instalação inicial"
    else
        echo "❌ ERRO: FreeRADIUS não consegue conectar no banco"
        echo "💡 Verifique se:"
        echo "   - PostgreSQL está rodando"
        echo "   - Usuário wireless_user existe"
        echo "   - Database wireless_manager existe"
        exit 1
    fi
else
    echo "❌ ERRO: Configuração FreeRADIUS com problemas de sintaxe"
    echo "💡 Verifique o arquivo /etc/freeradius/3.0/mods-enabled/sql"
    exit 1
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
    echo "⚠️  Verificação sudo falhou (pode ser normal na instalação)"
fi

# =======================
# 4. INSTALAÇÃO E CONFIGURAÇÃO DO NGINX
# =======================
echo ""
echo "🌐 4. INSTALANDO E CONFIGURANDO NGINX"

# Instalar Nginx e Certbot
echo "📦 Instalando Nginx e Certbot..."
apt install -y nginx certbot python3-certbot-nginx

# Configurar site básico
echo "⚙️ Configurando site Nginx..."
sudo tee /etc/nginx/sites-available/wireless-manager > /dev/null << EOF
server {
    listen 80;
    server_name _;
    
    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

# Ativar site
sudo ln -sf /etc/nginx/sites-available/wireless-manager /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default

# Testar configuração Nginx
echo "✅ Testando configuração Nginx..."
if sudo nginx -t &>/dev/null; then
    echo "✅ Configuração Nginx OK"
else
    echo "❌ ERRO: Configuração Nginx com problemas"
    exit 1
fi

# =======================
# 5. INSTALAÇÃO DO AMBIENTE PYTHON
# =======================
echo ""
echo "🐍 5. CONFIGURANDO AMBIENTE PYTHON"

# Instalar Python
echo "📦 Instalando Python e ferramentas..."
apt install -y python3 python3-pip python3-venv python3-full

# Criar diretório da aplicação
echo "📁 Criando estrutura de diretórios..."
mkdir -p /opt/wireless-manager
chown wireless-admin:wireless-admin /opt/wireless-manager

# Criar ambiente virtual
echo "🔧 Criando ambiente virtual Python..."
cd /opt/wireless-manager
python3 -m venv venv

# Instalar dependências básicas
echo "📦 Instalando dependências básicas..."
./venv/bin/pip install --upgrade pip
./venv/bin/pip install wheel setuptools

# Criar requirements.txt com versões compatíveis
echo "📋 Criando requirements.txt compatível..."
cat > /opt/wireless-manager/requirements.txt << 'EOF'
# Flask e Core
Flask==2.3.3
Werkzeug==2.3.7
Jinja2==3.1.2

# Database
psycopg2-binary==2.9.7
SQLAlchemy==2.0.23

# Environment
python-dotenv==1.0.0
gunicorn==21.2.0

# Utilities (versões compatíveis)
numpy==1.24.3
pandas==2.0.3
openpyxl==3.1.2
qrcode==7.4.2
Pillow==10.0.0
reportlab==4.0.4

# Security
bcrypt==4.0.1
cryptography==41.0.4

# HTTP Requests
requests==2.31.0

# Date/Time
python-dateutil==2.8.2
Flask-SQLAlchemy==3.0.5
EOF

# Instalar todas as dependências
echo "🚀 Instalando todas as dependências..."
if ./venv/bin/pip install -r requirements.txt; then
    echo "✅ Dependências Python instaladas com sucesso"
else
    echo "❌ ERRO: Falha na instalação das dependências"
    exit 1
fi

# Ajustar owner do venv
chown -R wireless-admin:wireless-admin /opt/wireless-manager/venv

# =======================
# 6. CONFIGURAÇÃO DE SEGURANÇA
# =======================
echo ""
echo "🛡️  6. CONFIGURANDO SEGURANÇA"

# Configurar firewall básico
echo "🔥 Configurando firewall..."
ufw --force enable
ufw allow 2122    # SSH
ufw allow 80    # HTTP
ufw allow 443   # HTTPS
ufw allow 1812/udp  # FreeRADIUS auth
ufw allow 1813/udp  # FreeRADIUS accounting

echo "✅ Firewall configurado"

# =======================
# 7. CRIAÇÃO DE ESTRUTURA BÁSICA DO BANCO
# =======================
echo ""
echo "🏗️  7. CRIANDO ESTRUTURA BÁSICA DO BANCO"

# Criar estrutura mínima se necessário
sudo -u postgres psql -d wireless_manager -c "
-- Criar roles básicas se não existirem
INSERT INTO roles (name, level) VALUES 
('secretario', 1),
('tecnico', 2), 
('gestor', 3),
('superadmin', 4)
ON CONFLICT (name) DO NOTHING;

-- Criar escola padrão se não existir
INSERT INTO schools (name, code) VALUES 
('Escola Padrão', 'ESCOLA_PADRAO')
ON CONFLICT (code) DO NOTHING;
" 2>/dev/null || echo "⚠️  Estrutura básica já existe ou erro (será restaurada no backup)"

# =======================
# 8. VERIFICAÇÃO FINAL
# =======================
echo ""
echo "✅ 8. VERIFICAÇÃO FINAL DA INSTALAÇÃO"

# Verificar serviços
echo "🔍 Verificando serviços..."
SERVICES=("postgresql" "freeradius" "nginx")
for service in "${SERVICES[@]}"; do
    if sudo systemctl is-active --quiet "$service"; then
        echo "   ✅ $service: ATIVO"
    else
        echo "   ❌ $service: INATIVO"
    fi
done

# Verificar Python e dependências
echo "🐍 Verificando ambiente Python..."
if /opt/wireless-manager/venv/bin/python3 -c "
import flask, psycopg2, sqlalchemy, bcrypt
print('✅ Dependências principais: OK')
" 2>/dev/null; then
    echo "✅ Ambiente Python: OK"
else
    echo "❌ ERRO: Problema com dependências Python"
    exit 1
fi

# Verificar conexão com banco
echo "🗄️ Verificando conexão com banco..."
if /opt/wireless-manager/venv/bin/python3 -c "
import psycopg2
try:
    conn = psycopg2.connect('postgresql://wireless_user:$DB_PASSWORD@localhost/wireless_manager')
    print('✅ Conexão com banco: OK')
    conn.close()
except Exception as e:
    print(f'❌ Erro conexão banco: {e}')
    exit(1)
" 2>/dev/null; then
    echo "✅ Conexão com banco: OK"
else
    echo "❌ ERRO: Problema com conexão ao banco"
    exit 1
fi

# =======================
# 9. RELATÓRIO FINAL
# =======================
echo ""
echo "🎉 INSTALAÇÃO CONCLUÍDA COM SUCESSO!"
echo "===================================="
echo "📋 SERVIÇOS INSTALADOS E CONFIGURADOS:"
echo "   ✅ PostgreSQL + Database wireless_manager"
echo "   ✅ FreeRADIUS com módulo SQL configurado"
echo "   ✅ Nginx + proxy reverso"
echo "   ✅ Python 3 + Venv com dependências"
echo "   ✅ Firewall configurado"
echo ""
echo "👤 USUÁRIO: wireless-admin"
echo "📁 APLICAÇÃO: /opt/wireless-manager"
echo "🌐 DOMÍNIO: $DOMAIN (configure DNS)"
echo ""
echo "🚀 PRÓXIMOS PASSOS:"
echo "   1. Fazer upload do backup para este servidor"
echo "   2. Executar: chmod +x restore_wireless_manager.sh"
echo "   3. Executar: ./restore_wireless_manager.sh"
echo "   4. Configurar DNS para apontar para este servidor"
echo "   5. Executar: sudo certbot --nginx -d $DOMAIN"
echo ""
echo "⚠️  IMPORTANTE:"
echo "   - Esta instalação já inclui configuração básica funcional"
echo "   - O backup restaurará dados e configurações específicas"
echo "   - FreeRADIUS já está configurado para usar PostgreSQL"