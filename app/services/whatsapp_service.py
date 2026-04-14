# -*- coding: utf-8 -*-
import requests
import json
from flask import current_app
from app.models.notification import SystemConfig

class WhatsAppService:
    """Cliente para o serviço Node.js WhatsApp"""
    
    def __init__(self):
        # Não inicializar base_url aqui - será definido nos métodos
        pass
    
    def _get_base_url(self):
        """Obtém a URL base dentro do contexto da aplicação"""
        with current_app.app_context():
            return SystemConfig.get_config('whatsapp_service_url', 'http://localhost:3001')
    
    def get_status(self):
        """Obtém status do serviço WhatsApp"""
        try:
            base_url = self._get_base_url()
            response = requests.get(f"{base_url}/api/status", timeout=10)
            if response.status_code == 200:
                data = response.json()
                # Atualizar status no sistema
                with current_app.app_context():
                    SystemConfig.set_config('whatsapp_status', data.get('status', 'unknown'))
                return data
            return {'success': False, 'error': f'HTTP {response.status_code}'}
        except requests.exceptions.RequestException as e:
            with current_app.app_context():
                SystemConfig.set_config('whatsapp_status', 'offline')
            return {'success': False, 'error': str(e)}
    
    def get_qr_code(self):
        """Obtém QR Code para autenticação"""
        try:
            base_url = self._get_base_url()
            response = requests.get(f"{base_url}/api/qr", timeout=10)
            if response.status_code == 200:
                data = response.json()
                if data.get('success') and data.get('qr_code'):
                    # Salvar QR code no sistema
                    with current_app.app_context():
                        SystemConfig.set_config('whatsapp_qr_code', data['qr_code'])
                        SystemConfig.set_config('whatsapp_qr_timestamp', data.get('timestamp', ''))
                        SystemConfig.set_config('whatsapp_status', 'qr_waiting')
                return data
            return {'success': False, 'error': f'HTTP {response.status_code}'}
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def send_message(self, phone, message):
        try:
            base_url = self._get_base_url()
            
            # Formatar telefone (remover caracteres não numéricos)
            phone_clean = ''.join(filter(str.isdigit, phone))
            
            # FALLBACK: Garantir formato 55XXXXXXXXXXX
            if phone_clean and not phone_clean.startswith('55'):
                phone_clean = '55' + phone_clean
                print(f"📞 Telefone formatado para padrão 55: {phone_clean}")
            
            payload = {
                'phone': phone_clean,
                'message': message
            }
            
            response = requests.post(
                f"{base_url}/api/send-message",
                json=payload,
                timeout=30
            )
            
            result = response.json()
            return result
            
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def restart_service(self):
        """Reinicia o serviço WhatsApp"""
        try:
            base_url = self._get_base_url()
            response = requests.post(f"{base_url}/api/restart", timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def stop_service(self):
        """Para o serviço WhatsApp"""
        try:
            base_url = self._get_base_url()
            response = requests.post(f"{base_url}/api/stop", timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def start_service(self):
        """Inicia o serviço WhatsApp"""
        try:
            base_url = self._get_base_url()
            response = requests.post(f"{base_url}/api/start", timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def clear_session(self):
        """Limpa sessão do WhatsApp"""
        try:
            base_url = self._get_base_url()
            response = requests.post(f"{base_url}/api/clear-session", timeout=10)
            return response.json()
        except requests.exceptions.RequestException as e:
            return {'success': False, 'error': str(e)}
    
    def health_check(self):
        """Verifica saúde do serviço"""
        try:
            base_url = self._get_base_url()
            response = requests.get(f"{base_url}/api/health", timeout=5)
            if response.status_code == 200:
                return {'success': True, 'status': 'online'}
            return {'success': False, 'status': 'offline'}
        except requests.exceptions.RequestException:
            return {'success': False, 'status': 'offline'}

# Instância global do serviço (sem inicialização no import)
whatsapp_service = WhatsAppService()