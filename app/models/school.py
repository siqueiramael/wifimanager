# -*- coding: utf-8 -*-
from app import db
from datetime import datetime

class School(db.Model):
    """Modelo para escolas - ATUALIZADO COM GRUPOS"""
    __tablename__ = 'schools'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    code = db.Column(db.String(20), unique=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relacionamentos
    users = db.relationship('UserSchool', backref='school', lazy=True)
    wifi_users = db.relationship('WiFiUser', backref='school', lazy=True)
    
    # Grupos fixos (não precisamos de tabela separada inicialmente)
    @property
    def grupos_disponiveis(self):
        return ['Professores', 'Alunos', 'Funcionários', 'Outros']
    
    def get_usuarios_por_grupo(self):
        """Retorna contagem de usuários por grupo"""
        from collections import defaultdict
        contagem = defaultdict(int)
        
        for user in self.wifi_users:
            contagem[user.grupo] += 1
        
        return dict(contagem)
    
    def to_dict(self):
        """Retorna representação em dicionário - ATUALIZADA"""
        usuarios_por_grupo = self.get_usuarios_por_grupo()
        
        return {
            'id': self.id,
            'name': self.name,
            'code': self.code,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'total_usuarios': len(self.wifi_users),
            'usuarios_por_grupo': usuarios_por_grupo,
            'grupos_disponiveis': self.grupos_disponiveis
        }
    
    def __repr__(self):
        return f'<School {self.code} - {self.name}>'