from app import db
from datetime import datetime, timedelta
import secrets

class WiFiUser(db.Model):
    """Modelo para usuários WiFi (ATUALIZADO)"""
    __tablename__ = 'wifi_users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    password = db.Column(db.String(128), nullable=False, default="trocar123")  # Senha padrão
    school_id = db.Column(db.Integer, db.ForeignKey('schools.id'), nullable=False)
    grupo = db.Column(db.String(32), nullable=False)  # Professores, Alunos, Funcionarios, Outros
    nome_completo = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255))
    telefone = db.Column(db.String(20))
    cpf = db.Column(db.String(14))
    rg = db.Column(db.String(20))
    matricula = db.Column(db.String(32))
    data_criacao = db.Column(db.DateTime, default=datetime.utcnow)
    ativo = db.Column(db.Boolean, default=True)
    ultimo_acesso = db.Column(db.DateTime)
    download_bytes = db.Column(db.BigInteger, default=0)
    upload_bytes = db.Column(db.BigInteger, default=0)
    
    # Relacionamentos
    tokens = db.relationship('WiFiToken', backref='wifi_user', lazy=True, cascade='all, delete-orphan')
    
    def generate_username(self):
        """Gera username automaticamente do email"""
        if self.email and '@' in self.email:
            return self.email.split('@')[0].lower()
        # Fallback: usar nome completo se não tiver email
        return self.nome_completo.lower().replace(' ', '.')[:20]
    
    def format_telefone(self, telefone):
        """Formata telefone para padrão brasileiro"""
        if not telefone:
            return None
        # Remove caracteres não numéricos
        nums = ''.join(filter(str.isdigit, telefone))
        if len(nums) == 11:
            return f"({nums[0:2]}) {nums[2:7]}-{nums[7:]}"
        elif len(nums) == 10:
            return f"({nums[0:2]}) {nums[2:6]}-{nums[6:]}"
        return telefone
    
    def format_cpf(self, cpf):
        """Formata CPF"""
        if not cpf:
            return None
        nums = ''.join(filter(str.isdigit, cpf))
        if len(nums) == 11:
            return f"{nums[0:3]}.{nums[3:6]}.{nums[6:9]}-{nums[9:]}"
        return cpf
    
    def before_save(self):
        """Executa antes de salvar no banco"""
        if not self.username:
            self.username = self.generate_username()
        
        # Formatar campos
        self.telefone = self.format_telefone(self.telefone)
        self.cpf = self.format_cpf(self.cpf)
    
    def to_dict(self):
        """Retorna representação em dicionário - ATUALIZADA"""
        return {
            'id': self.id,
            'username': self.username,
            'school_id': self.school_id,
            'school_name': self.school.name if self.school else None,
            'school_code': self.school.code if self.school else None,
            'grupo': self.grupo,
            'nome_completo': self.nome_completo,
            'email': self.email,
            'telefone': self.telefone,
            'cpf': self.cpf,
            'rg': self.rg,
            'matricula': self.matricula,
            'data_criacao': self.data_criacao.isoformat() if self.data_criacao else None,
            'ativo': self.ativo,
            'ultimo_acesso': self.ultimo_acesso.isoformat() if self.ultimo_acesso else None,
            'download_mb': round(self.download_bytes / (1024 * 1024), 2) if self.download_bytes else 0,
            'upload_mb': round(self.upload_bytes / (1024 * 1024), 2) if self.upload_bytes else 0
        }
    
    
    def gerar_token_primeiro_acesso(self, dias_validade=30, criado_por="sistema"):
        """Gera token para primeiro acesso do usuário - INVALIDA ANTERIORES"""
        try:
            # Invalidar tokens anteriores primeiro
            self.invalidar_tokens_anteriores()
            
            # Criar novo token
            token = WiFiToken(
                username=self.username,
                created_by=criado_por
            )
            token.generate_token(dias_validade)
            
            db.session.add(token)
            db.session.commit()
            
            print(f"✅ Token gerado para {self.username}: {token.token[:8]}...")
            return token
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Erro ao gerar token para {self.username}: {e}")
            return None

    def invalidar_tokens_anteriores(self):
        """Invalida todos os tokens anteriores do usuário"""
        try:
            tokens_anteriores = WiFiToken.query.filter_by(
                username=self.username, 
                used=False
            ).all()
            
            for token in tokens_anteriores:
                token.used = True
                token.used_at = datetime.utcnow()
                print(f"🔄 Token anterior invalidado: {token.token[:8]}...")
            
            db.session.commit()
            return len(tokens_anteriores)
            
        except Exception as e:
            db.session.rollback()
            print(f"❌ Erro ao invalidar tokens anteriores: {e}")
            return 0

    def obter_token_ativo(self):
        """Retorna o token ativo do usuário, se existir"""
        return WiFiToken.query.filter_by(
            username=self.username, 
            used=False
        ).filter(
            WiFiToken.expires_at > datetime.utcnow()
        ).first()

    def get_tokens_history(self):
        """Retorna histórico completo de tokens do usuário"""
        return WiFiToken.query.filter_by(
            username=self.username
        ).order_by(WiFiToken.created_at.desc()).all()


    def __repr__(self):
        return f'<WiFiUser {self.username} - {self.grupo} - {self.school.code if self.school else "Sem escola"}>'



class WiFiToken(db.Model):
    """Modelo para tokens de primeiro acesso"""
    __tablename__ = 'wifi_tokens'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), db.ForeignKey('wifi_users.username'), nullable=False, index=True)
    token = db.Column(db.String(64), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    used = db.Column(db.Boolean, default=False)
    used_at = db.Column(db.DateTime)
    created_by = db.Column(db.String(80))  # Usuário admin que criou o token

    def get_short_link(self, base_url=None):
        """Retorna link encurtado para o token"""
        from app.services.url_shortener import url_shortener
        
        if not base_url:
            from flask import request
            base_url = request.host_url.rstrip('/')
        
        link_longo = f"{base_url}/trocar-senha?token={self.token}"
        
        # Encurta a URL
        link_curto = url_shortener.encurtar_url(link_longo)
        
        return link_curto
    
    def generate_token(self, days_valid=30):
        """Gera um token seguro"""
        self.token = secrets.token_urlsafe(32)
        self.expires_at = datetime.utcnow() + timedelta(days=days_valid)
    
    def is_valid(self):
        """Verifica se o token é válido"""
        return not self.used and datetime.utcnow() < self.expires_at
    
    def mark_used(self):
        """Marca token como usado"""
        self.used = True
        self.used_at = datetime.utcnow()
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        return {
            'id': self.id,
            'username': self.username,
            'token': self.token,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'expires_at': self.expires_at.isoformat() if self.expires_at else None,
            'used': self.used,
            'used_at': self.used_at.isoformat() if self.used_at else None,
            'created_by': self.created_by,
            'is_valid': self.is_valid(),
            'expires_soon': (self.expires_at - datetime.utcnow()).days < 7 if self.expires_at else False
        }
    
    def __repr__(self):
        status = "valid" if self.is_valid() else "used" if self.used else "expired"
        return f'<WiFiToken {self.token[:8]}... - {status}>'