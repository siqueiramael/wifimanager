# -*- coding: utf-8 -*-
from app import db
from datetime import datetime
import bcrypt

class Role(db.Model):
    """Modelo para roles hierárquicos"""
    __tablename__ = 'roles'
    
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), unique=True, nullable=False)
    level = db.Column(db.Integer, unique=True, nullable=False)
    
    # Relacionamento
    users = db.relationship('AdminUser', backref='role_ref', lazy=True)
    
    def __repr__(self):
        return f'<Role {self.name} (level {self.level})>'

class AdminUser(db.Model):
    """Modelo para usuários administrativos - USANDO BCRYPT DIRETAMENTE"""
    
    __tablename__ = 'admin_users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120))
    
    # APENAS role_id
    role_id = db.Column(db.Integer, db.ForeignKey('roles.id'), nullable=True)
    
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacionamentos
    schools = db.relationship('UserSchool', backref='admin_user', lazy=True, cascade='all, delete-orphan')
    
    def set_password(self, password):
        """Define a senha do usuário usando bcrypt"""
        salt = bcrypt.gensalt()
        self.password_hash = bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')
    
    def check_password(self, password):
        """Verifica a senha do usuário usando bcrypt"""
        try:
            return bcrypt.checkpw(password.encode('utf-8'), self.password_hash.encode('utf-8'))
        except Exception as e:
            print(f"Erro ao verificar senha: {e}")
            return False
    
    def update_last_login(self):
        """Atualiza último login"""
        self.last_login = datetime.utcnow()
        db.session.commit()
    
    @property
    def role(self):
        """Property para compatibilidade - retorna o nome da role"""
        return self.role_ref.name if self.role_ref else 'secretario'
    
    def has_role(self, required_role):
        """Verifica se usuário tem a role necessária"""
        roles_hierarchy = {
            'superadmin': ['superadmin', 'gestor', 'tecnico', 'secretario'],
            'gestor': ['gestor', 'tecnico', 'secretario'],
            'tecnico': ['tecnico', 'secretario'],
            'secretario': ['secretario']
        }
        
        current_role = self.role
        user_roles = roles_hierarchy.get(current_role, [])
        return required_role in user_roles
    
    def get_accessible_school_ids(self):
        """Retorna IDs das escolas que o usuário tem acesso"""
        from .school import School
        
        if self.has_role('superadmin'):
            return [school.id for school in School.query.all()]
        else:
            return [us.school_id for us in self.schools]
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        current_role = self.role
        role_level = self.role_ref.level if self.role_ref else 1
        
        return {
            'id': self.id,
            'username': self.username,
            'full_name': self.full_name,
            'email': self.email,
            'role': current_role,
            'role_level': role_level,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None,
            'schools_count': len(self.schools)
        }
    
    def __repr__(self):
        return f'<AdminUser {self.username} - {self.role}>'

class UserSchool(db.Model):
    """Tabela de relacionamento usuário-escola"""
    __tablename__ = 'user_schools'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('admin_users.id'), nullable=False)
    school_id = db.Column(db.Integer, db.ForeignKey('schools.id'), nullable=False)
        
    # Unique constraint
    __table_args__ = (db.UniqueConstraint('user_id', 'school_id', name='unique_user_school'),)
    
    def __repr__(self):
        return f'<UserSchool user:{self.user_id} school:{self.school_id}>'