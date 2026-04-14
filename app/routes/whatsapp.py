# -*- coding: utf-8 -*-
from flask import Blueprint, render_template, request, jsonify, flash
from app.services.whatsapp_service import whatsapp_service
from app.models.notification import SystemConfig
from app.utils.auth_decorators import role_required
import json

whatsapp_bp = Blueprint('whatsapp', __name__)

@whatsapp_bp.route('/whatsapp/dashboard')
@role_required('operador')
def whatsapp_dashboard():
    """Dashboard do WhatsApp"""
    return render_template('whatsapp_dashboard.html')

@whatsapp_bp.route('/api/whatsapp/status')
@role_required('operador')
def api_whatsapp_status():
    """API para obter status do WhatsApp"""
    try:
        status = whatsapp_service.get_status()
        return jsonify(status)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/qr-code')
@role_required('operador')
def api_whatsapp_qr_code():
    """API para obter QR Code"""
    try:
        qr_data = whatsapp_service.get_qr_code()
        return jsonify(qr_data)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/send-message', methods=['POST'])
@role_required('operador')
def api_whatsapp_send_message():
    """API para enviar mensagem via WhatsApp"""
    try:
        data = request.get_json()
        phone = data.get('phone')
        message = data.get('message')
        
        if not phone or not message:
            return jsonify({'success': False, 'error': 'Telefone e mensagem são obrigatórios'}), 400
        
        result = whatsapp_service.send_message(phone, message)
        return jsonify(result)
        
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/restart', methods=['POST'])
@role_required('tecnico')
def api_whatsapp_restart():
    """API para reiniciar serviço WhatsApp"""
    try:
        result = whatsapp_service.restart_service()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/stop', methods=['POST'])
@role_required('tecnico')
def api_whatsapp_stop():
    """API para parar serviço WhatsApp"""
    try:
        result = whatsapp_service.stop_service()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/start', methods=['POST'])
@role_required('tecnico')
def api_whatsapp_start():
    """API para iniciar serviço WhatsApp"""
    try:
        result = whatsapp_service.start_service()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/clear-session', methods=['POST'])
@role_required('tecnico')
def api_whatsapp_clear_session():
    """API para limpar sessão do WhatsApp"""
    try:
        result = whatsapp_service.clear_session()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/health')
@role_required('operador')
def api_whatsapp_health():
    """API para verificar saúde do serviço"""
    try:
        result = whatsapp_service.health_check()
        return jsonify(result)
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/webhook', methods=['POST'])
def api_whatsapp_webhook():
    """Webhook para receber eventos do serviço Node.js"""
    try:
        data = request.get_json()
        event = data.get('event')
        event_data = data.get('data', {})
        
        print(f"📱 Webhook WhatsApp: {event} - {event_data}")
        
        # Atualizar status no sistema baseado no evento
        if event == 'qr_ready':
            SystemConfig.set_config('whatsapp_status', 'qr_waiting')
            SystemConfig.set_config('whatsapp_qr_code', event_data.get('qr_code', ''))
            SystemConfig.set_config('whatsapp_qr_timestamp', event_data.get('timestamp', ''))
        
        elif event == 'connected':
            SystemConfig.set_config('whatsapp_status', 'connected')
            SystemConfig.set_config('whatsapp_qr_code', '')
            SystemConfig.set_config('whatsapp_qr_timestamp', '')
        
        elif event == 'disconnected':
            SystemConfig.set_config('whatsapp_status', 'disconnected')
        
        elif event == 'auth_failure':
            SystemConfig.set_config('whatsapp_status', 'auth_failure')
        
        return jsonify({'success': True, 'message': 'Webhook recebido'})
        
    except Exception as e:
        print(f"❌ Erro no webhook WhatsApp: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/api/whatsapp/config', methods=['GET', 'POST'])
@role_required('tecnico')
def api_whatsapp_config():
    """API para gerenciar configurações do WhatsApp"""
    try:
        if request.method == 'GET':
            # Retornar configurações atuais
            configs = {
                'service_url': SystemConfig.get_config('whatsapp_service_url', 'http://localhost:3001'),
                'status': SystemConfig.get_config('whatsapp_status', 'disconnected'),
                'template_whatsapp': SystemConfig.get_config('notification_template_whatsapp', '')
            }
            return jsonify({'success': True, 'configs': configs})
        
        else:  # POST
            data = request.get_json()
            service_url = data.get('service_url')
            template_whatsapp = data.get('template_whatsapp')
            
            if service_url:
                SystemConfig.set_config('whatsapp_service_url', service_url)
            
            if template_whatsapp:
                SystemConfig.set_config('notification_template_whatsapp', template_whatsapp)
            
            # Atualizar instância do serviço
            whatsapp_service.base_url = SystemConfig.get_config('whatsapp_service_url', 'http://localhost:3001')
            
            return jsonify({'success': True, 'message': 'Configurações atualizadas'})
            
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@whatsapp_bp.route('/test', methods=['GET'])
def test_connection():
    """Testa a conexão com o WhatsApp"""
    try:
        # CORREÇÃO: usar whatsapp_service em vez de WhatsAppService()
        status = whatsapp_service.get_status()
        
        return jsonify({
            'success': True,
            'status': status,
            'message': 'Conexão WhatsApp está funcionando'
        })
    except Exception as e:
        print(f"Erro no teste de conexão WhatsApp: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500