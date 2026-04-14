# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, session, flash, redirect, url_for, request, jsonify
from app.models.user import AdminUser, Role
from app.models.school import School
from app.models.wifi import WiFiUser
from datetime import datetime
from app.utils.auth_decorators import login_required, admin_required
from app import db
import bcrypt


admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/admin/users')
@login_required
@admin_required
def users():
    """Gestão de usuários administrativos"""
    users_list = AdminUser.query.all()
    return render_template('admin_users.html', users=users_list)

@admin_bp.route('/admin/schools')
@login_required  
@admin_required
def schools():
    """Gestão de escolas - ATUALIZADA COM ESTATÍSTICAS"""
    schools_list = School.query.all()
    
    # Calcular estatísticas
    total_usuarios = sum(len(school.wifi_users) for school in schools_list)
    escolas_com_usuarios = sum(1 for school in schools_list if school.wifi_users)
    
    return render_template('admin_schools.html', 
                         schools=schools_list,
                         total_usuarios=total_usuarios,
                         escolas_com_usuarios=escolas_com_usuarios)

@admin_bp.route('/admin/config')
@login_required
@admin_required
def config():
    """Configurações do sistema"""
    return render_template('admin_config.html')

# CRUD DE USUÁRIOS - FUNCIONALIDADES REAIS
@admin_bp.route('/admin/create-user', methods=['GET', 'POST'])
@login_required
@admin_required
def create_user():
    """Criar usuário administrativo"""
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            role_id = request.form.get('role_id')
            is_active = request.form.get('is_active') == 'on'
            
            # Validações
            if not username or not full_name or not password or not role_id:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('admin.create_user'))
            
            if len(password) < 6:
                flash('A senha deve ter pelo menos 6 caracteres.', 'error')
                return redirect(url_for('admin.create_user'))
            
            # Verificar se usuário já existe
            if AdminUser.query.filter_by(username=username).first():
                flash('Usuário já existe no sistema.', 'error')
                return redirect(url_for('admin.create_user'))
            
            # Criar hash da senha
            password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            
            # Criar usuário
            user = AdminUser(
                username=username,
                password_hash=password_hash,
                full_name=full_name,
                email=email or None,
                role_id=int(role_id),
                is_active=is_active
            )
            
            db.session.add(user)
            db.session.commit()
            
            flash(f'Usuário {username} criado com sucesso!', 'success')
            return redirect(url_for('admin.users'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao criar usuário: {str(e)}', 'error')
            return redirect(url_for('admin.create_user'))
    
    # GET - Mostrar formulário
    roles = Role.query.all()
    return render_template('admin_user_form.html', user=None, roles=roles)

@admin_bp.route('/admin/edit-user/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_user(user_id):
    """Editar usuário administrativo"""
    user = AdminUser.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            full_name = request.form.get('full_name', '').strip()
            email = request.form.get('email', '').strip()
            role_id = request.form.get('role_id')
            is_active = request.form.get('is_active') == 'on'
            
            # Validações
            if not full_name or not role_id:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('admin.edit_user', user_id=user_id))
            
            # Atualizar usuário
            user.full_name = full_name
            user.email = email or None
            user.role_id = int(role_id)
            user.is_active = is_active
            
            db.session.commit()
            
            flash(f'Usuário {user.username} atualizado com sucesso!', 'success')
            return redirect(url_for('admin.users'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar usuário: {str(e)}', 'error')
            return redirect(url_for('admin.edit_user', user_id=user_id))
    
    # GET - Mostrar formulário
    roles = Role.query.all()
    return render_template('admin_user_form.html', user=user, roles=roles)

@admin_bp.route('/admin/change-password/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def change_password(user_id):
    """Alterar senha do usuário"""
    user = AdminUser.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            new_password = request.form.get('new_password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            # Validações
            if not new_password or not confirm_password:
                flash('Preencha todos os campos.', 'error')
                return redirect(url_for('admin.change_password', user_id=user_id))
            
            if new_password != confirm_password:
                flash('As senhas não coincidem.', 'error')
                return redirect(url_for('admin.change_password', user_id=user_id))
            
            if len(new_password) < 6:
                flash('A senha deve ter pelo menos 6 caracteres.', 'error')
                return redirect(url_for('admin.change_password', user_id=user_id))
            
            # Atualizar senha
            password_hash = bcrypt.hashpw(new_password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            user.password_hash = password_hash
            
            db.session.commit()
            
            flash(f'Senha do usuário {user.username} alterada com sucesso!', 'success')
            return redirect(url_for('admin.users'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao alterar senha: {str(e)}', 'error')
            return redirect(url_for('admin.change_password', user_id=user_id))
    
    # GET - Mostrar formulário
    return render_template('admin_change_password.html', user=user)

@admin_bp.route('/admin/users/<int:user_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_user(user_id):
    """Excluir usuário administrativo"""
    try:
        user = AdminUser.query.get_or_404(user_id)
        
        # Não permitir excluir a si mesmo
        if user.username == session.get('username'):
            return {'success': False, 'message': 'Você não pode excluir seu próprio usuário.'}
        
        db.session.delete(user)
        db.session.commit()
        
        return {'success': True, 'message': f'Usuário {user.username} excluído com sucesso!'}
        
    except Exception as e:
        db.session.rollback()
        return {'success': False, 'message': f'Erro ao excluir usuário: {str(e)}'}


# =============================================
# CRUD ESCOLAS - NOVAS ROTAS
# =============================================

@admin_bp.route('/admin/schools/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_school():
    """Criar nova escola"""
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            code = request.form.get('code', '').strip().upper()
            
            # Validações
            if not name or not code:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('admin.create_school'))
            
            # Verificar se código já existe
            if School.query.filter_by(code=code).first():
                flash('Código da escola já existe no sistema.', 'error')
                return redirect(url_for('admin.create_school'))
            
            # Criar escola
            school = School(
                name=name,
                code=code
            )
            
            db.session.add(school)
            db.session.commit()
            
            flash(f'Escola {name} criada com sucesso!', 'success')
            return redirect(url_for('admin.schools'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao criar escola: {str(e)}', 'error')
            return redirect(url_for('admin.create_school'))
    
    # GET - Mostrar formulário
    return render_template('admin_school_form.html', school=None)

@admin_bp.route('/admin/schools/edit/<int:school_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_school(school_id):
    """Editar escola existente"""
    school = School.query.get_or_404(school_id)
    
    if request.method == 'POST':
        try:
            name = request.form.get('name', '').strip()
            code = request.form.get('code', '').strip().upper()
            
            # Validações
            if not name or not code:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('admin.edit_school', school_id=school_id))
            
            # Verificar se código já existe (excluindo a própria escola)
            existing_school = School.query.filter_by(code=code).first()
            if existing_school and existing_school.id != school.id:
                flash('Código da escola já existe no sistema.', 'error')
                return redirect(url_for('admin.edit_school', school_id=school_id))
            
            # Atualizar escola
            school.name = name
            school.code = code
            
            db.session.commit()
            
            flash(f'Escola {name} atualizada com sucesso!', 'success')
            return redirect(url_for('admin.schools'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar escola: {str(e)}', 'error')
            return redirect(url_for('admin.edit_school', school_id=school_id))
    
    # GET - Mostrar formulário
    return render_template('admin_school_form.html', school=school)

@admin_bp.route('/admin/schools/delete/<int:school_id>', methods=['POST'])
@login_required
@admin_required
def delete_school(school_id):
    """Excluir escola"""
    try:
        school = School.query.get_or_404(school_id)
        
        # Verificar se há usuários associados
        if school.wifi_users:
            return {
                'success': False, 
                'message': f'Não é possível excluir a escola {school.name} porque existem usuários WiFi associados a ela.'
            }
        
        db.session.delete(school)
        db.session.commit()
        
        return {
            'success': True, 
            'message': f'Escola {school.name} excluída com sucesso!'
        }
        
    except Exception as e:
        db.session.rollback()
        return {
            'success': False, 
            'message': f'Erro ao excluir escola: {str(e)}'
        }

# =============================================
# DASHBOARD DA ESCOLA - NOVAS ROTAS
# =============================================

@admin_bp.route('/escolas/<int:school_id>')
@login_required
@admin_required
def school_dashboard(school_id):
    """Dashboard específico de uma escola"""
    school = School.query.get_or_404(school_id)
    
    # Estatísticas detalhadas
    usuarios_por_grupo = school.get_usuarios_por_grupo()
    total_usuarios = len(school.wifi_users)
    
    # Usuários recentes (últimos 10)
    usuarios_recentes = sorted(
        school.wifi_users, 
        key=lambda u: u.data_criacao or datetime.min, 
        reverse=True
    )[:10]
    
    return render_template('school_dashboard.html',
                         school=school,
                         usuarios_por_grupo=usuarios_por_grupo,
                         total_usuarios=total_usuarios,
                         usuarios_recentes=usuarios_recentes)


@admin_bp.route('/escolas/<int:school_id>/usuarios')
@login_required
@admin_required
def school_users(school_id):
    """Gestão de usuários WiFi de uma escola específica"""
    school = School.query.get_or_404(school_id)
    
    # Buscar usuários desta escola
    usuarios_escola = school.wifi_users
    
    # Estatísticas por grupo
    usuarios_por_grupo = school.get_usuarios_por_grupo()
    
    # Grupos disponíveis com contagem
    grupos_com_contagem = []
    for grupo in school.grupos_disponiveis:
        grupos_com_contagem.append({
            'nome': grupo,
            'quantidade': usuarios_por_grupo.get(grupo, 0)
        })
    
    return render_template('school_users.html',
                         school=school,
                         usuarios=usuarios_escola,
                         grupos_com_contagem=grupos_com_contagem,
                         total_usuarios=len(usuarios_escola))



@admin_bp.route('/escolas/<int:school_id>/usuarios/novo', methods=['GET', 'POST'])
@login_required
@admin_required
def create_school_user(school_id):
    """Criar novo usuário WiFi em uma escola específica"""
    school = School.query.get_or_404(school_id)
    
    if request.method == 'POST':
        try:
            # Coletar dados do formulário
            nome_completo = request.form.get('nome_completo', '').strip()
            email = request.form.get('email', '').strip().lower()
            grupo = request.form.get('grupo')
            telefone = request.form.get('telefone', '').strip()
            cpf = request.form.get('cpf', '').strip()
            rg = request.form.get('rg', '').strip()
            matricula = request.form.get('matricula', '').strip()
            
            # Validações básicas
            if not nome_completo or not email or not grupo:
                flash('Preencha nome completo, email e grupo.', 'error')
                return redirect(url_for('admin.create_school_user', school_id=school_id))
            
            # Gerar username automaticamente
            username = email.split('@')[0].lower() if '@' in email else nome_completo.lower().replace(' ', '.')[:20]
            
            # Verificar se username já existe
            if WiFiUser.query.filter_by(username=username).first():
                flash(f'Username "{username}" já existe. Use um email diferente.', 'error')
                return redirect(url_for('admin.create_school_user', school_id=school_id))
            
            # Criar usuário JÁ ASSOCIADO À ESCOLA
            user = WiFiUser(
                username=username,
                password="trocar123",  # Senha padrão
                school_id=school.id,  # Escola já definida
                grupo=grupo,
                nome_completo=nome_completo,
                email=email,
                telefone=telefone,
                cpf=cpf,
                rg=rg,
                matricula=matricula,
                ativo=True
            )
            
            # Aplicar formatações
            user.before_save()
            
            db.session.add(user)
            db.session.commit()
            
            flash(f'Usuário WiFi {nome_completo} criado com sucesso na escola {school.name}!', 'success')
            flash(f'Username: {username} | Senha inicial: trocar123', 'info')
            return redirect(url_for('admin.school_users', school_id=school_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao criar usuário: {str(e)}', 'error')
            return redirect(url_for('admin.create_school_user', school_id=school_id))
    
    # GET - Mostrar formulário
    grupos = ['Professores', 'Alunos', 'Funcionários', 'Outros']
    return render_template('school_user_form.html', 
                         user=None, 
                         school=school,
                         grupos=grupos)


@admin_bp.route('/escolas/<int:school_id>/usuarios/editar/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_school_user(school_id, user_id):
    """Editar usuário WiFi em uma escola específica"""
    school = School.query.get_or_404(school_id)
    user = WiFiUser.query.get_or_404(user_id)
    
    # Verificar se o usuário pertence à escola
    if user.school_id != school.id:
        flash('Usuário não pertence a esta escola.', 'error')
        return redirect(url_for('admin.school_users', school_id=school_id))
    
    if request.method == 'POST':
        try:
            # Coletar dados do formulário
            nome_completo = request.form.get('nome_completo', '').strip()
            email = request.form.get('email', '').strip().lower()
            grupo = request.form.get('grupo')
            telefone = request.form.get('telefone', '').strip()
            cpf = request.form.get('cpf', '').strip()
            rg = request.form.get('rg', '').strip()
            matricula = request.form.get('matricula', '').strip()
            ativo = request.form.get('ativo') == 'on'
            
            # NOVO: Coletar e validar senha se fornecida
            nova_senha = request.form.get('nova_senha', '').strip()
            confirmar_senha = request.form.get('confirmar_senha', '').strip()
            
            if nova_senha or confirmar_senha:
                # Se um campo foi preenchido, validar ambos
                if not nova_senha or not confirmar_senha:
                    flash('Preencha ambos os campos de senha para alterar.', 'error')
                    return redirect(url_for('admin.edit_school_user', school_id=school_id, user_id=user_id))
                
                if nova_senha != confirmar_senha:
                    flash('As senhas não coincidem.', 'error')
                    return redirect(url_for('admin.edit_school_user', school_id=school_id, user_id=user_id))
                
                if len(nova_senha) < 6:
                    flash('A senha deve ter pelo menos 6 caracteres.', 'error')
                    return redirect(url_for('admin.edit_school_user', school_id=school_id, user_id=user_id))
                
                # Senha válida - atualizar
                user.password = nova_senha
                user.ultimo_acesso = datetime.utcnow()
                flash('Senha alterada com sucesso!', 'success')

            # Validações
            if not nome_completo or not email or not grupo:
                flash('Preencha nome completo, email e grupo.', 'error')
                return redirect(url_for('admin.edit_school_user', school_id=school_id, user_id=user_id))
            
            # Atualizar usuário
            user.nome_completo = nome_completo
            user.email = email
            user.grupo = grupo
            user.telefone = telefone
            user.cpf = cpf
            user.rg = rg
            user.matricula = matricula
            user.ativo = ativo
            
            # Aplicar formatações
            user.before_save()
            
            db.session.commit()
            
            flash(f'Usuário WiFi {nome_completo} atualizado com sucesso!', 'success')
            return redirect(url_for('admin.school_users', school_id=school_id))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar usuário: {str(e)}', 'error')
            return redirect(url_for('admin.edit_school_user', school_id=school_id, user_id=user_id))
    
    # GET - Mostrar formulário
    grupos = ['Professores', 'Alunos', 'Funcionários', 'Outros']
    return render_template('school_user_form.html', 
                         user=user, 
                         school=school,
                         grupos=grupos)


@admin_bp.route('/escolas/<int:school_id>/usuarios/excluir/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def delete_school_user(school_id, user_id):
    """Excluir usuário WiFi de uma escola específica - VERSÃO SIMPLIFICADA"""
    print(f"🎯 DELETE chamado: school_id={school_id}, user_id={user_id}")
    
    try:
        # Buscar usuário (forma mais simples)
        user = WiFiUser.query.filter_by(id=user_id, school_id=school_id).first()
        
        if not user:
            print("❌ Usuário não encontrado ou não pertence à escola")
            return jsonify({'success': False, 'message': 'Usuário não encontrado.'})
        
        print(f"✅ Usuário encontrado: {user.nome_completo}")
        
        # Excluir
        db.session.delete(user)
        db.session.commit()
        
        print("✅ Usuário excluído com sucesso")
        return jsonify({
            'success': True, 
            'message': f'Usuário {user.nome_completo} excluído com sucesso!'
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"❌ ERRO: {str(e)}")
        return jsonify({
            'success': False, 
            'message': f'Erro ao excluir usuário: {str(e)}'
        })

# =============================================
# GERAÇÃO DE TOKENS PARA NOTIFICAÇÕES INDIVIDUAIS
# =============================================

@admin_bp.route('/admin/wifi-users/generate-token/<int:user_id>', methods=['POST'])
@login_required
@admin_required
def generate_wifi_user_token(user_id):
    """Gera token para usuário WiFi - PARA NOTIFICAÇÕES INDIVIDUAIS"""
    try:
        user = WiFiUser.query.get_or_404(user_id)
        
        # Gerar token
        token = user.gerar_token_primeiro_acesso(criado_por="notificacao_individual")
        
        if not token:
            return jsonify({
                'success': False,
                'error': 'Não foi possível gerar token para o usuário'
            }), 500
        
        # Obter link encurtado
        try:
            from app.services.url_shortener import url_shortener
            link_longo = f"{request.host_url}trocar-senha?token={token.token}"
            link_curto = url_shortener.encurtar_url(link_longo)
        except Exception as e:
            print(f"⚠️ Erro ao encurtar URL, usando original: {e}")
            link_curto = f"{request.host_url}trocar-senha?token={token.token}"
        
        return jsonify({
            'success': True,
            'token': token.token,
            'link': link_curto,
            'message': f'Token gerado com sucesso para {user.nome_completo}'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'error': f'Erro ao gerar token: {str(e)}'
        }), 500