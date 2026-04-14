# -*- coding: utf-8 -*-
from functools import wraps
from flask import session, flash, redirect, url_for

def login_required(f):
    """Decorator para exigir login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            flash('Acesso negado. Faça login para continuar.', 'error')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_ou_superior_required(f):
    """Decorator para admin ou roles superiores (admin, superadmin)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            flash('Acesso negado. Faça login para continuar.', 'error')
            return redirect(url_for('auth.login'))
        
        user_role = session.get('user_role')
        if not user_role:
            flash('Permissões insuficientes.', 'error')
            return redirect(url_for('dashboard.index'))
        
        # Roles que têm permissão (admin e superadmin)
        allowed_roles = ['admin', 'superadmin']
        
        if user_role not in allowed_roles:
            flash('Acesso restrito. Apenas administradores ou superiores.', 'error')
            return redirect(url_for('dashboard.index'))
        
        return f(*args, **kwargs)
    return decorated_function

def role_required(required_role):
    """Decorator para exigir role específica"""
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get('logged_in'):
                flash('Acesso negado. Faça login para continuar.', 'error')
                return redirect(url_for('auth.login'))
            
            user_role = session.get('user_role')
            if not user_role:
                flash('Permissões insuficientes.', 'error')
                return redirect(url_for('dashboard.index'))
            
            # Verificar hierarquia de roles
            roles_hierarchy = {
                'superadmin': ['superadmin', 'admin', 'tecnico', 'operador'],
                'admin': ['admin', 'tecnico', 'operador'],
                'tecnico': ['tecnico', 'operador'],
                'operador': ['operador']
            }
            
            user_roles = roles_hierarchy.get(user_role, [])
            if required_role not in user_roles:
                flash('Acesso restrito. Permissões insuficientes.', 'error')
                return redirect(url_for('dashboard.index'))
            
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Decorators específicos por role
def superadmin_required(f):
    return role_required('superadmin')(f)

def admin_required(f):
    return role_required('admin')(f)

def tecnico_required(f):
    return role_required('tecnico')(f)

def operador_required(f):
    return role_required('operador')(f)