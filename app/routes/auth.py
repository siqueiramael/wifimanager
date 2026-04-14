# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, request, session, flash, redirect, url_for
from app.models.user import AdminUser
from app.utils.auth_decorators import login_required
from app import db

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Página de login"""
    if session.get('logged_in'):
        return redirect(url_for('dashboard.index'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        
        # Buscar usuário
        user = AdminUser.query.filter_by(username=username, is_active=True).first()
        
        if user and user.check_password(password):
            # Login bem-sucedido
            session['logged_in'] = True
            session['username'] = user.username
            session['user_role'] = user.role
            session['full_name'] = user.full_name
            
            # Atualizar último login
            user.update_last_login()
            
            flash(f'Login realizado! Bem-vindo, {user.full_name} ({user.role}).', 'success')
            return redirect(url_for('dashboard.index'))
        else:
            flash('Usuário ou senha incorretos.', 'error')
    
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    """Logout do sistema"""
    session.clear()
    flash('Logout realizado com sucesso!', 'success')
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile')
@login_required
def profile():
    """Perfil do usuário logado"""
    user = AdminUser.query.filter_by(username=session.get('username')).first()
    return render_template('profile.html', user=user)