# -*- coding: utf-8 -*-
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from config import config
import bcrypt

db = SQLAlchemy()

def create_app(config_name='default'):
    """Factory function para criar a aplicação Flask"""
    
    app = Flask(__name__)
    
    # Carregar configurações
    app.config.from_object(config[config_name])
    
    # Inicializar extensões
    db.init_app(app)
    
    # Registrar blueprints
    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.admin import admin_bp
    from app.routes.wifi import wifi_bp
    from app.routes.radius import radius_bp
    from app.routes.notifications import notifications_bp
    from app.routes.whatsapp import whatsapp_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(wifi_bp)
    app.register_blueprint(radius_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(whatsapp_bp)

    # Criar tabelas do banco
    with app.app_context():
        db.create_all()
        # init_default_data()  # COMENTADO TEMPORARIAMENTE
    
    return app

def init_default_data():
    """Inicializar dados padrão do sistema"""
    from app.models.user import AdminUser, Role
    import bcrypt
    
    # Verificar roles existentes e criar apenas as que faltam
    existing_roles = {role.name: role for role in Role.query.all()}
    
    roles_to_create = [
        {'name': 'operador', 'level': 1},
        {'name': 'tecnico', 'level': 2},
        {'name': 'admin', 'level': 3},
        {'name': 'superadmin', 'level': 4}
    ]
    
    for role_data in roles_to_create:
        if role_data['name'] not in existing_roles:
            try:
                role = Role(**role_data)
                db.session.add(role)
                db.session.commit()
                print(f"✅ Role criada: {role_data['name']}")
            except Exception as e:
                db.session.rollback()
                print(f"⚠️  Erro ao criar role {role_data['name']}: {e}")
    
    # Criar usuário admin padrão se não existir
    if not AdminUser.query.filter_by(username='admin').first():
        superadmin_role = Role.query.filter_by(name='superadmin').first()
        if superadmin_role:
            # Criar hash com bcrypt
            password_hash = bcrypt.hashpw('admin123'.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            admin_user = AdminUser(
                username='admin',
                password_hash=password_hash,
                full_name='Administrador Principal',
                email='admin@escola.com',
                role_id=superadmin_role.id,
                is_active=True
            )
            db.session.add(admin_user)
            db.session.commit()
            print("✅ Usuário admin padrão criado: admin / admin123")
        else:
            print("❌ Role superadmin não encontrada para criar usuário admin")