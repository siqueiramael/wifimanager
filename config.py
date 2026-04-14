# -*- coding: utf-8 -*-
import os
from datetime import timedelta

class Config:
    """Configurações base da aplicação"""
    
    # Segurança
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'wireless-manager-super-secret-key-2024-@educararaquara'
    
    # Banco de dados - FORÇAR PostgreSQL
    DATABASE_URL = os.environ.get('DATABASE_URL')
    if not DATABASE_URL:
        DATABASE_URL = 'postgresql://wireless_user:T3id2k22@localhost/wireless_manager'
    
    SQLALCHEMY_DATABASE_URI = DATABASE_URL
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Sessão
    SESSION_TYPE = 'filesystem'
    PERMANENT_SESSION_LIFETIME = timedelta(hours=24)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SECURE = False  # True em produção com HTTPS
    SESSION_COOKIE_SAMESITE = 'Lax'
    
    # FreeRADIUS
    RADIUS_DB_HOST = os.environ.get('RADIUS_DB_HOST', 'localhost')
    RADIUS_DB_PORT = os.environ.get('RADIUS_DB_PORT', 1812)
    RADIUS_SECRET = os.environ.get('RADIUS_SECRET', 'testing123')
    
    # Sistema de Roles
    ROLES = {
        'superadmin': ['superadmin', 'admin', 'tecnico', 'operador'],
        'admin': ['admin', 'tecnico', 'operador'],
        'tecnico': ['tecnico', 'operador'],
        'operador': ['operador']
    }
    
    # Configurações do Sistema
    PASSWORD_MIN_LENGTH = int(os.environ.get('PASSWORD_MIN_LENGTH', 6))
    TOKEN_EXPIRY_DAYS = int(os.environ.get('TOKEN_EXPIRY_DAYS', 30))
    MAX_LOGIN_ATTEMPTS = int(os.environ.get('MAX_LOGIN_ATTEMPTS', 5))
    
    # Upload
    MAX_FILE_SIZE = int(os.environ.get('MAX_FILE_SIZE', 16777216))  # 16MB
    ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}

class DevelopmentConfig(Config):
    """Configurações de desenvolvimento"""
    DEBUG = True
    TESTING = False
    SQLALCHEMY_ECHO = True  # Mostra queries SQL no console

class ProductionConfig(Config):
    """Configurações de produção"""
    DEBUG = False
    TESTING = False
    SESSION_COOKIE_SECURE = True

class TestingConfig(Config):
    """Configurações de teste"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'

# Configuração atual
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}