# -*- coding: utf-8 -*-
from .auth import auth_bp
from .dashboard import dashboard_bp  
from .admin import admin_bp
from .wifi import wifi_bp
from .notifications import notifications_bp
from .whatsapp import whatsapp_bp

__all__ = ['auth_bp', 'dashboard_bp', 'admin_bp', 'wifi_bp', 'notifications_bp', 'whatsapp_bp']