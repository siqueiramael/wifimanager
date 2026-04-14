# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, session
from app.models.user import AdminUser
from app.models.school import School
from app.models.wifi import WiFiUser
from app.utils.auth_decorators import login_required
from app import db

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    """Dashboard principal - SUPER SIMPLIFICADO"""
    
    try:
        # Estatísticas básicas SEM relacionamentos complexos
        stats = {
            'total_schools': School.query.count(),
            'total_users': AdminUser.query.filter_by(is_active=True).count(),
            'total_wifi_users': WiFiUser.query.count(),
            'active_wifi_users': WiFiUser.query.filter_by(ativo=True).count()
        }
        
        user = AdminUser.query.filter_by(username=session.get('username')).first()
        
        return render_template('dashboard.html', 
                             stats=stats, 
                             user=user,
                             user_role=session.get('user_role', 'secretario'))
    
    except Exception as e:
        # Fallback ULTRA seguro
        print(f"Erro no dashboard: {e}")
        return render_template('dashboard.html', 
                             stats={'total_schools': 0, 'total_users': 1, 'total_wifi_users': 0, 'active_wifi_users': 0}, 
                             user=None,
                             user_role=session.get('user_role', 'secretario'))
@dashboard_bp.route('/estatisticas')
@login_required
def estatisticas():
    """Página de estatísticas - PLACEHOLDER"""
    return render_template('estatisticas.html')

@dashboard_bp.route('/relatorios')  
@login_required
def relatorios():
    """Página de relatórios - PLACEHOLDER"""
    return render_template('relatorios.html')
