# -*- coding: utf-8 -*-
import os
import sys

# Adiciona o diretório atual ao path
sys.path.insert(0, os.path.dirname(__file__))

try:
    from app import create_app
    from flask import session
    
    app = create_app('default')
    
    @app.context_processor
    def inject_roles():
        return {
            'user_role': session.get('user_role', 'operador'),
            'username': session.get('username'),
            'full_name': session.get('full_name')
        }
    
    if __name__ == '__main__':
        print("=" * 70)
        print("🚀 Sistema Wireless Manager - PREVIEW")
        print("=" * 70)
        app.run(host='0.0.0.0', port=5000, debug=True)
        
except Exception as e:
    print(f"❌ Erro ao iniciar aplicação: {e}")
    import traceback
    traceback.print_exc()
