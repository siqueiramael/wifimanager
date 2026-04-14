# -*- coding: utf-8 -*-
from app import db
from datetime import datetime

class Notification(db.Model):
    """Modelo para histórico de notificações"""
    __tablename__ = 'notifications'
    
    id = db.Column(db.Integer, primary_key=True)
    wifi_user_id = db.Column(db.Integer, db.ForeignKey('wifi_users.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False)  # 'whatsapp', 'email'
    mensagem = db.Column(db.Text)
    status = db.Column(db.String(20), default='pendente')  # 'pendente', 'enviado', 'erro'
    data_envio = db.Column(db.DateTime, default=datetime.utcnow)
    data_entrega = db.Column(db.DateTime)
    erro = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacionamentos
    wifi_user = db.relationship('WiFiUser', backref='notifications', lazy=True)
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        return {
            'id': self.id,
            'wifi_user_id': self.wifi_user_id,
            'username': self.wifi_user.username if self.wifi_user else None,
            'nome_completo': self.wifi_user.nome_completo if self.wifi_user else None,
            'tipo': self.tipo,
            'mensagem': self.mensagem,
            'status': self.status,
            'data_envio': self.data_envio.isoformat() if self.data_envio else None,
            'data_entrega': self.data_entrega.isoformat() if self.data_entrega else None,
            'erro': self.erro,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f'<Notification {self.id} - {self.tipo} - {self.status}>'

class SystemConfig(db.Model):
    """Modelo para configurações do sistema"""
    __tablename__ = 'system_config'
    
    id = db.Column(db.Integer, primary_key=True)
    chave = db.Column(db.String(100), unique=True, nullable=False)
    valor = db.Column(db.Text)
    descricao = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    @classmethod
    def get_config(cls, chave, default=None):
        """Obtém valor de configuração"""
        config = cls.query.filter_by(chave=chave).first()
        return config.valor if config else default
    
    @classmethod
    def set_config(cls, chave, valor, descricao=None):
        """Define valor de configuração"""
        config = cls.query.filter_by(chave=chave).first()
        if config:
            config.valor = valor
            if descricao:
                config.descricao = descricao
        else:
            config = cls(chave=chave, valor=valor, descricao=descricao)
            db.session.add(config)
        
        db.session.commit()
        return config
    
    def __repr__(self):
        return f'<SystemConfig {self.chave} = {self.valor}>'