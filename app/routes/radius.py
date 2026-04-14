# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, request, session, jsonify, redirect, url_for, flash
from app.utils.auth_decorators import login_required, admin_required
from app import db
from app.models.radius import RadiusClient
import subprocess
import os
import re
import secrets

radius_bp = Blueprint('radius', __name__)

# =============================================
# CONFIGURAÇÕES DE CAMINHOS E PERMISSÕES
# =============================================

# Caminhos absolutos para comandos do sistema
SYSTEMCTL_CMD = '/bin/systemctl'
RADTEST_CMD = '/usr/bin/radtest'
SUDO_CMD = '/usr/bin/sudo'

def command_exists(cmd):
    """Verificar se comando existe no sistema"""
    return os.path.exists(cmd)

def run_system_command(cmd, use_sudo=True, timeout=10):
    """Executar comando do sistema de forma segura"""
    try:
        if use_sudo and command_exists(SUDO_CMD):
            full_cmd = [SUDO_CMD] + cmd
        else:
            full_cmd = cmd
            
        result = subprocess.run(
            full_cmd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return result
    except Exception as e:
        raise Exception(f"Erro ao executar comando: {str(e)}")

# =============================================
# CONFIGURAÇÃO FREE RADIUS - ROTAS PRINCIPAIS
# =============================================

@radius_bp.route('/admin/radius')
@login_required
@admin_required
def radius_dashboard():
    """Dashboard de configuração do FreeRADIUS"""
    # Coletar informações do serviço
    service_status = get_radius_service_status()
    clients_count = RadiusClient.query.count()
    
    return render_template('radius_dashboard.html',
                         service_status=service_status,
                         clients_count=clients_count)

@radius_bp.route('/admin/radius/clients')
@login_required
@admin_required
def radius_clients():
    """Gerenciar clients RADIUS"""
    clients = RadiusClient.query.all()
    return render_template('radius_clients.html', clients=clients)

@radius_bp.route('/admin/radius/clients/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_radius_client():
    """Adicionar novo client RADIUS"""
    if request.method == 'POST':
        try:
            nasname = request.form.get('nasname', '').strip()
            shortname = request.form.get('shortname', '').strip()
            secret = request.form.get('secret', '').strip()
            description = request.form.get('description', '').strip()
            
            # Validações
            if not nasname or not shortname or not secret:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('radius.add_radius_client'))
            
            # Validar formato IP/CIDR
            if not validate_ip_cidr(nasname):
                flash('Formato de IP/CIDR inválido. Use: 192.168.1.1 ou 192.168.1.0/24', 'error')
                return redirect(url_for('radius.add_radius_client'))
            
            # Verificar se client já existe
            if RadiusClient.query.filter_by(shortname=shortname).first():
                flash(f'Client "{shortname}" já existe.', 'error')
                return redirect(url_for('radius.add_radius_client'))
            
            # Criar novo client
            client = RadiusClient(
                nasname=nasname,
                shortname=shortname,
                secret=secret,
                description=description,
                type='other'
            )
            
            db.session.add(client)
            db.session.commit()
            
            flash(f'Client RADIUS "{shortname}" adicionado com sucesso!', 'success')
            # Reiniciar serviço para aplicar mudanças
            restart_radius_service()
            return redirect(url_for('radius.radius_clients'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao adicionar client: {str(e)}', 'error')
            return redirect(url_for('radius.add_radius_client'))
    
    # GET - Gerar secret automática
    auto_secret = generate_secure_secret()
    return render_template('radius_client_form.html', client=None, auto_secret=auto_secret)

@radius_bp.route('/admin/radius/clients/edit/<int:client_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_radius_client(client_id):
    """Editar client RADIUS existente"""
    client = RadiusClient.query.get_or_404(client_id)
    
    if request.method == 'POST':
        try:
            nasname = request.form.get('nasname', '').strip()
            shortname = request.form.get('shortname', '').strip()
            secret = request.form.get('secret', '').strip()
            description = request.form.get('description', '').strip()
            
            # Validações
            if not nasname or not shortname or not secret:
                flash('Preencha todos os campos obrigatórios.', 'error')
                return redirect(url_for('radius.edit_radius_client', client_id=client_id))
            
            # Validar formato IP/CIDR
            if not validate_ip_cidr(nasname):
                flash('Formato de IP/CIDR inválido. Use: 192.168.1.1 ou 192.168.1.0/24', 'error')
                return redirect(url_for('radius.edit_radius_client', client_id=client_id))
            
            # Verificar se shortname já existe (excluindo o próprio)
            existing = RadiusClient.query.filter_by(shortname=shortname).first()
            if existing and existing.id != client.id:
                flash(f'Client "{shortname}" já existe.', 'error')
                return redirect(url_for('radius.edit_radius_client', client_id=client_id))
            
            # Atualizar client
            client.nasname = nasname
            client.shortname = shortname
            client.secret = secret
            client.description = description
            
            db.session.commit()
            
            flash(f'Client RADIUS "{shortname}" atualizado com sucesso!', 'success')
            # Reiniciar serviço para aplicar mudanças
            restart_radius_service()
            return redirect(url_for('radius.radius_clients'))
            
        except Exception as e:
            db.session.rollback()
            flash(f'Erro ao atualizar client: {str(e)}', 'error')
            return redirect(url_for('radius.edit_radius_client', client_id=client_id))
    
    # GET - Mostrar formulário
    return render_template('radius_client_form.html', client=client)

@radius_bp.route('/admin/radius/clients/delete/<int:client_id>', methods=['POST'])
@login_required
@admin_required
def delete_radius_client(client_id):
    """Excluir client RADIUS"""
    try:
        client = RadiusClient.query.get_or_404(client_id)
        client_name = client.shortname
        
        db.session.delete(client)
        db.session.commit()
        
        # Reiniciar serviço para aplicar mudanças
        restart_radius_service()
        
        return jsonify({
            'success': True,
            'message': f'Client "{client_name}" excluído com sucesso!'
        })
            
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'success': False,
            'message': f'Erro ao excluir client: {str(e)}'
        })

# =============================================
# ROTAS EXISTENTES (mantidas para compatibilidade)
# =============================================

@radius_bp.route('/admin/radius/test')
@login_required
@admin_required
def radius_test():
    """Página de testes RADIUS"""
    return render_template('radius_test.html')

@radius_bp.route('/admin/radius/test-connection', methods=['POST'])
@login_required
@admin_required
def test_radius_connection():
    """Testar conectividade RADIUS"""
    try:
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        
        if not username or not password:
            return jsonify({
                'success': False,
                'message': 'Forneça username e password para teste'
            })
        
        # Testar autenticação RADIUS
        result = test_radius_auth(username, password)
        
        return jsonify(result)
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Erro no teste: {str(e)}'
        })

@radius_bp.route('/admin/radius/service/restart', methods=['POST'])
@login_required
@admin_required
def restart_radius_service_route():
    """Reiniciar serviço FreeRADIUS"""
    try:
        result = restart_radius_service()
        return jsonify(result)
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Erro ao reiniciar serviço: {str(e)}'
        })

@radius_bp.route('/admin/radius/service/status')
@login_required
@admin_required
def radius_service_status():
    """Status do serviço FreeRADIUS"""
    try:
        status = get_radius_service_status()
        return jsonify(status)
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Erro ao obter status: {str(e)}'
        })

# =============================================
# FUNÇÕES AUXILIARES - CORRIGIDAS
# =============================================

def get_radius_service_status():
    """Obter status do serviço FreeRADIUS"""
    try:
        if not command_exists(SYSTEMCTL_CMD):
            return {
                'success': False,
                'active': False,
                'status': 'systemctl não encontrado',
                'details': f'Comando {SYSTEMCTL_CMD} não disponível'
            }
        
        # Verificar status básico
        result = run_system_command([SYSTEMCTL_CMD, 'is-active', 'freeradius'], use_sudo=True)
        is_active = result.stdout.strip() == 'active'
        
        # Obter detalhes do status
        status_result = run_system_command([SYSTEMCTL_CMD, 'status', 'freeradius'], use_sudo=True)
        
        return {
            'success': True,
            'active': is_active,
            'status': result.stdout.strip(),
            'details': status_result.stdout if status_result.stdout else status_result.stderr
        }
        
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'active': False,
            'status': 'timeout',
            'details': 'Timeout ao verificar status'
        }
    except Exception as e:
        return {
            'success': False,
            'active': False,
            'status': 'error',
            'details': str(e)
        }

def validate_ip_cidr(ipaddr):
    """Validar formato IP/CIDR"""
    ip_cidr_pattern = r'^(\d{1,3}\.){3}\d{1,3}(/\d{1,2})?$'
    return re.match(ip_cidr_pattern, ipaddr) is not None

def generate_secure_secret():
    """Gerar secret segura automática"""
    return f"radius_secret_{secrets.token_urlsafe(16)}"

def restart_radius_service():
    """Reiniciar serviço FreeRADIUS"""
    try:
        if not command_exists(SYSTEMCTL_CMD):
            return {
                'success': False,
                'message': f'Comando {SYSTEMCTL_CMD} não encontrado'
            }
        
        result = run_system_command([SYSTEMCTL_CMD, 'restart', 'freeradius'], use_sudo=True, timeout=30)
        
        if result.returncode == 0:
            return {
                'success': True,
                'message': 'Serviço FreeRADIUS reiniciado com sucesso!'
            }
        else:
            return {
                'success': False,
                'message': f'Erro ao reiniciar: {result.stderr}'
            }
            
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'message': 'Timeout ao reiniciar serviço'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'Erro: {str(e)}'
        }

def test_radius_auth(username, password):
    """Testar autenticação RADIUS"""
    try:
        if not command_exists(RADTEST_CMD):
            return {
                'success': False,
                'message': f'radtest não encontrado. Instale: sudo apt install freeradius-utils',
                'details': f'Comando {RADTEST_CMD} não disponível'
            }
        
        # Usar radtest para testar autenticação
        result = run_system_command([
            RADTEST_CMD, username, password, 'localhost', '0', 'testing123'
        ], use_sudo=True, timeout=10)
        
        output = result.stdout + result.stderr
        
        if 'Received Access-Accept' in output:
            return {
                'success': True,
                'message': '✅ Autenticação bem-sucedida!',
                'details': output
            }
        elif 'Received Access-Reject' in output:
            return {
                'success': False,
                'message': '❌ Autenticação rejeitada - credenciais inválidas',
                'details': output
            }
        else:
            return {
                'success': False,
                'message': '❌ Falha na conexão RADIUS',
                'details': output
            }
            
    except subprocess.TimeoutExpired:
        return {
            'success': False,
            'message': '❌ Timeout no teste de autenticação'
        }
    except Exception as e:
        return {
            'success': False,
            'message': f'❌ Erro no teste: {str(e)}'
        }