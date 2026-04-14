from app import db
from .user import AdminUser, Role, UserSchool
from .wifi import WiFiUser, WiFiToken
from .school import School
from .radius import RadiusClient
from .notification import Notification, SystemConfig

__all__ = [
    'AdminUser', 
    'Role', 
    'UserSchool',
    'WiFiUser', 
    'WiFiToken',
    'School',
    'RadiusClient',
    'Notification',
    'SystemConfig'
]