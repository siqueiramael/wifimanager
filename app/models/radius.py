from app import db
from datetime import datetime

class RadiusClient(db.Model):
    """Modelo para clients RADIUS (equivalente à tabela nas)"""
    __tablename__ = 'nas'
    
    id = db.Column(db.Integer, primary_key=True)
    nasname = db.Column(db.String(128), nullable=False)  # IP/CIDR
    shortname = db.Column(db.String(32), nullable=False, unique=True)  # Nome único
    type = db.Column(db.String(30), default='other')
    secret = db.Column(db.String(60), nullable=False)  # Senha RADIUS
    description = db.Column(db.Text)
    community = db.Column(db.String(50))
    ports = db.Column(db.Integer)
    school_id = db.Column(db.Integer, db.ForeignKey('schools.id'))  # Opcional: vincular a escola
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relacionamento opcional com escola
    school = db.relationship('School', backref='radius_clients', lazy=True)
    
    def before_save(self):
        """Executa antes de salvar no banco"""
        if not self.shortname:
            # Gerar shortname baseado no nasname se não fornecido
            self.shortname = self.nasname.replace('/', '_').replace('.', '_')
    
    def to_dict(self):
        """Retorna representação em dicionário"""
        return {
            'id': self.id,
            'nasname': self.nasname,
            'shortname': self.shortname,
            'type': self.type,
            'secret': '••••••' if self.secret else '',  # Mask secret
            'description': self.description,
            'community': self.community,
            'ports': self.ports,
            'school_id': self.school_id,
            'school_name': self.school.name if self.school else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }
    
    def __repr__(self):
        return f'<RadiusClient {self.shortname} - {self.nasname}>'