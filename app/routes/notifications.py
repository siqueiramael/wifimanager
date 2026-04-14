# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, request, jsonify, flash
from app import db
from app.models.wifi import WiFiUser
from app.models.notification import Notification, SystemConfig
from app.services.whatsapp_service import whatsapp_service
from app.utils.auth_decorators import role_required
import json

notifications_bp = Blueprint('notifications', __name__)

@notifications_bp.route('/notificacoes')
@role_required('operador')
def notificacoes_dashboard():
    """Dashboard de notificações"""
    return render_template('notificacoes.html')

@notifications_bp.route('/api/notificacoes/historico')
@role_required('operador')
def api_historico_notificacoes():
    """API para histórico de notificações"""
    try:
        pagina = request.args.get('pagina', 1, type=int)
        por_pagina = request.args.get('por_pagina', 20, type=int)
        tipo = request.args.get('tipo', '')
        status = request.args.get('status', '')
        
        # Query base
        query = Notification.query.join(WiFiUser)
        
        # Aplicar filtros
        if tipo:
            query = query.filter(Notification.tipo == tipo)
        if status:
            query = query.filter(Notification.status == status)
        
        # Paginação
        notificacoes_paginadas = query.order_by(Notification.data_envio.desc()).paginate(
            page=pagina, per_page=por_pagina, error_out=False
        )
        
        notificacoes = [notif.to_dict() for notif in notificacoes_paginadas.items]
        
        return jsonify({
            'success': True,
            'notificacoes': notificacoes,
            'pagina': pagina,
            'por_pagina': por_pagina,
            'total': notificacoes_paginadas.total,
            'paginas': notificacoes_paginadas.pages
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/notificacoes/enviar-individual', methods=['POST'])
@role_required('operador')
def api_enviar_notificacao_individual():
    """API para enviar notificação individual"""
    try:
        data = request.get_json()
        username = data.get('username')
        canais = data.get('canais', [])
        mensagem_personalizada = data.get('mensagem', '')
        
        if not username or not canais:
            return jsonify({'success': False, 'error': 'Username e canais são obrigatórios'}), 400
        
        # Buscar usuário
        usuario = WiFiUser.query.filter_by(username=username).first()
        if not usuario:
            return jsonify({'success': False, 'error': 'Usuário não encontrado'}), 404
        
        resultados = []
        
        # Enviar WhatsApp
        if 'whatsapp' in canais and usuario.telefone:
            template = SystemConfig.get_config('notification_template_whatsapp')
            mensagem = mensagem_personalizada or template
            
            # Substituir variáveis
            mensagem_final = mensagem.replace('{nome}', usuario.nome_completo or usuario.username)
            mensagem_final = mensagem_final.replace('{usuario}', usuario.username)
            mensagem_final = mensagem_final.replace('{escola}', usuario.school.name if usuario.school else '')
            mensagem_final = mensagem_final.replace('{grupo}', usuario.grupo)
            
            # Buscar token ativo para o link
            from app.models.wifi import WiFiToken
            token_ativo = WiFiToken.query.filter_by(username=username, used=False).first()
            if token_ativo and token_ativo.is_valid():
                link = f"{request.host_url}trocar-senha?token={token_ativo.token}"
                mensagem_final = mensagem_final.replace('{link}', link)
            
            resultado_whatsapp = whatsapp_service.send_message(usuario.telefone, mensagem_final)
            
            # Registrar notificação
            notif = Notification(
                wifi_user_id=usuario.id,
                tipo='whatsapp',
                mensagem=mensagem_final,
                status='enviado' if resultado_whatsapp.get('success') else 'erro',
                erro=resultado_whatsapp.get('error')
            )
            db.session.add(notif)
            
            resultados.append({
                'canal': 'whatsapp',
                'sucesso': resultado_whatsapp.get('success', False),
                'mensagem': resultado_whatsapp.get('error', 'Mensagem enfileirada com sucesso')
            })
        
        # Enviar Email (placeholder - implementar depois)
        if 'email' in canais and usuario.email:
            # TODO: Implementar envio de email
            resultados.append({
                'canal': 'email',
                'sucesso': False,
                'mensagem': 'Serviço de email não implementado ainda'
            })
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'resultados': resultados,
            'message': 'Notificações processadas'
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/notificacoes/estatisticas')
@role_required('operador')
def api_estatisticas_notificacoes():
    """API para estatísticas de notificações"""
    try:
        total = Notification.query.count()
        enviados = Notification.query.filter_by(status='enviado').count()
        pendentes = Notification.query.filter_by(status='pendente').count()
        erros = Notification.query.filter_by(status='erro').count()
        
        return jsonify({
            'success': True,
            'estatisticas': {
                'total': total,
                'enviados': enviados,
                'pendentes': pendentes,
                'erros': erros
            }
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/contatos/buscar')
@role_required('operador')
def api_buscar_contatos():
    """API para buscar contatos/usuários"""
    try:
        termo = request.args.get('termo', '')
        
        if not termo:
            return jsonify({'success': False, 'error': 'Termo de busca é obrigatório'}), 400
        
        # Buscar usuários que correspondem ao termo
        usuarios = WiFiUser.query.filter(
            (WiFiUser.username.ilike(f'%{termo}%')) |
            (WiFiUser.nome_completo.ilike(f'%{termo}%')) |
            (WiFiUser.email.ilike(f'%{termo}%'))
        ).limit(20).all()
        
        contatos = []
        for usuario in usuarios:
            contatos.append({
                'username': usuario.username,
                'nome_completo': usuario.nome_completo,
                'email': usuario.email,
                'telefone': usuario.telefone,
                'escola': usuario.school.name if usuario.school else '',
                'grupo': usuario.grupo,
                'cpf': usuario.cpf,
                'matricula': usuario.matricula,
                'tem_whatsapp': bool(usuario.telefone),
                'tem_email': bool(usuario.email)
            })
        
        return jsonify({
            'success': True,
            'contatos': contatos
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/contatos/massa')
@role_required('operador')
def api_contatos_massa():
    """API para listar contatos para envio em massa"""
    try:
        escola = request.args.get('escola', '')
        grupo = request.args.get('grupo', '')
        com_whatsapp = request.args.get('com_whatsapp') == 'true'
        com_email = request.args.get('com_email') == 'true'
        
        query = WiFiUser.query.filter_by(ativo=True)
        
        # Aplicar filtros
        if escola:
            query = query.join(WiFiUser.school).filter(WiFiUser.school.has(name=escola))
        if grupo:
            query = query.filter(WiFiUser.grupo == grupo)
        if com_whatsapp:
            query = query.filter(WiFiUser.telefone.isnot(None))
        if com_email:
            query = query.filter(WiFiUser.email.isnot(None))
        
        usuarios = query.limit(100).all()
        
        contatos = []
        for usuario in usuarios:
            contatos.append({
                'username': usuario.username,
                'nome_completo': usuario.nome_completo,
                'email': usuario.email,
                'telefone': usuario.telefone,
                'escola': usuario.school.name if usuario.school else '',
                'grupo': usuario.grupo,
                'tem_whatsapp': bool(usuario.telefone),
                'tem_email': bool(usuario.email)
            })
        
        return jsonify({
            'success': True,
            'contatos': contatos
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/contatos/escolas')
@role_required('operador')
def api_listar_escolas():
    """API para listar escolas disponíveis"""
    try:
        from app.models.school import School
        escolas = School.query.all()
        
        nomes_escolas = [escola.name for escola in escolas]
        
        return jsonify({
            'success': True,
            'escolas': nomes_escolas
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@notifications_bp.route('/api/contatos/grupos')
@role_required('operador')
def api_listar_grupos():
    """API para listar grupos disponíveis"""
    try:
        grupos = db.session.query(WiFiUser.grupo).distinct().all()
        nomes_grupos = [grupo[0] for grupo in grupos if grupo[0]]
        
        return jsonify({
            'success': True,
            'grupos': nomes_grupos
        })
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500