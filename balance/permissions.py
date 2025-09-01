from rest_framework import permissions
from django.contrib.auth import get_user_model

User = get_user_model()

class IsOwnerOrMedicalStaff(permissions.BasePermission):
    """
    Permiso personalizado que permite:
    - A los pacientes solo acceder a sus propios datos
    - A doctoras y enfermeras acceder a todos los datos
    """
    
    def has_permission(self, request, view):
        # Requiere autenticación
        if not request.user or not request.user.is_authenticated:
            return False
        return True
    
    def has_object_permission(self, request, view, obj):
        # Superusuarios tienen acceso completo
        if request.user.is_superuser:
            return True
            
        # Doctoras y enfermeras tienen acceso completo
        if request.user.role in ['doctora', 'enfermera']:
            return True
            
        # Pacientes solo pueden acceder a sus propios datos
        if request.user.role == 'paciente':
            # Para DiaBalance, verificar si pertenece al usuario
            if hasattr(obj, 'usuario'):
                return obj.usuario == request.user
            # Para Intercambio, verificar a través del día
            elif hasattr(obj, 'dia') and hasattr(obj.dia, 'usuario'):
                return obj.dia.usuario == request.user
                
        return False

class IsMedicalStaff(permissions.BasePermission):
    """
    Permiso solo para personal médico (doctoras y enfermeras)
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role in ['doctora', 'enfermera'] or request.user.is_superuser

class IsDoctor(permissions.BasePermission):
    """
    Permiso solo para doctoras
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role == 'doctora' or request.user.is_superuser

class IsPatientOwner(permissions.BasePermission):
    """
    Permiso para que los pacientes solo accedan a sus propios datos
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return True
    
    def has_object_permission(self, request, view, obj):
        if request.user.is_superuser:
            return True
            
        if request.user.role == 'paciente':
            if hasattr(obj, 'usuario'):
                return obj.usuario == request.user
            elif hasattr(obj, 'dia') and hasattr(obj.dia, 'usuario'):
                return obj.dia.usuario == request.user
                
        return request.user.role in ['doctora', 'enfermera']

class ReadOnlyForNurses(permissions.BasePermission):
    """
    Permiso que permite a las enfermeras solo lectura en ciertos endpoints
    """
    
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
            
        # Superusuarios y doctoras tienen acceso completo
        if request.user.is_superuser or request.user.role == 'doctora':
            return True
            
        # Enfermeras solo pueden leer
        if request.user.role == 'enfermera':
            return request.method in permissions.SAFE_METHODS
            
        # Pacientes tienen acceso según otros permisos
        return request.user.role == 'paciente'