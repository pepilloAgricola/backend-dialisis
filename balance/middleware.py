import logging
import json
from django.utils.deprecation import MiddlewareMixin
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()
security_logger = logging.getLogger('security')
balance_logger = logging.getLogger('balance')

class SecurityAuditMiddleware(MiddlewareMixin):
    """
    Middleware para auditoría de seguridad y logging de acciones médicas
    """
    
    SENSITIVE_PATHS = [
        '/api/dias/',
        '/api/intercambios/',
        '/api/users/',
        '/admin/'
    ]
    
    CRITICAL_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE']
    
    def process_request(self, request):
        """Procesar request entrante"""
        request.start_time = timezone.now()
        
        # Log de accesos a endpoints sensibles
        if any(request.path.startswith(path) for path in self.SENSITIVE_PATHS):
            user_info = 'Anonymous'
            if request.user.is_authenticated:
                user_info = f"{request.user.username} ({request.user.role})"
            
            security_logger.info(
                f"ACCESS: {request.method} {request.path} by {user_info} "
                f"from {self.get_client_ip(request)}"
            )
    
    def process_response(self, request, response):
        """Procesar response saliente"""
        if hasattr(request, 'start_time'):
            duration = timezone.now() - request.start_time
            
            # Log de operaciones críticas
            if (request.method in self.CRITICAL_METHODS and 
                any(request.path.startswith(path) for path in self.SENSITIVE_PATHS)):
                
                user_info = 'Anonymous'
                if request.user.is_authenticated:
                    user_info = f"{request.user.username} ({request.user.role})"
                
                # Log exitoso o fallido
                if 200 <= response.status_code < 300:
                    level = 'INFO'
                    status = 'SUCCESS'
                elif 400 <= response.status_code < 500:
                    level = 'WARNING'
                    status = 'CLIENT_ERROR'
                else:
                    level = 'ERROR'
                    status = 'SERVER_ERROR'
                
                log_message = (
                    f"OPERATION: {request.method} {request.path} "
                    f"by {user_info} - {status} ({response.status_code}) "
                    f"in {duration.total_seconds():.3f}s"
                )
                
                if level == 'INFO':
                    security_logger.info(log_message)
                elif level == 'WARNING':
                    security_logger.warning(log_message)
                else:
                    security_logger.error(log_message)
        
        return response
    
    def get_client_ip(self, request):
        """Obtener IP del cliente"""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip

class MedicalDataValidationMiddleware(MiddlewareMixin):
    """
    Middleware para validaciones adicionales de datos médicos
    """
    
    def process_request(self, request):
        """Validar datos médicos en requests"""
        if request.method in ['POST', 'PUT', 'PATCH']:
            if '/api/intercambios/' in request.path:
                try:
                    if hasattr(request, 'body') and request.body:
                        data = json.loads(request.body.decode('utf-8'))
                        self.validate_intercambio_data(data, request)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    pass  # Dejar que Django maneje errores de parsing
        
        return None
    
    def validate_intercambio_data(self, data, request):
        """Validar datos de intercambio"""
        infusion = data.get('infusion')
        drenaje = data.get('drenaje')
        
        # Log de valores extremos
        if infusion and (infusion < 500 or infusion > 3000):
            balance_logger.warning(
                f"EXTREME_VALUE: Infusion {infusion}ml by {request.user.username} "
                f"- Outside normal range (500-3000ml)"
            )
        
        if drenaje and (drenaje < 0 or drenaje > 4000):
            balance_logger.warning(
                f"EXTREME_VALUE: Drenaje {drenaje}ml by {request.user.username} "
                f"- Outside normal range (0-4000ml)"
            )
        
        # Log de balances críticos
        if infusion and drenaje:
            balance = drenaje - infusion
            if balance < -800 or balance > 1500:
                balance_logger.warning(
                    f"CRITICAL_BALANCE: {balance}ml by {request.user.username} "
                    f"- Requires medical attention"
                )

class RateLimitingMiddleware(MiddlewareMixin):
    """
    Middleware básico para rate limiting por usuario
    """
    
    def __init__(self, get_response):
        self.get_response = get_response
        self.user_requests = {}  # En producción usar Redis o cache
        super().__init__(get_response)
    
    def process_request(self, request):
        """Verificar rate limiting"""
        if request.user.is_authenticated:
            user_id = request.user.id
            now = timezone.now()
            
            # Limpiar requests antiguos (más de 1 hora)
            if user_id in self.user_requests:
                self.user_requests[user_id] = [
                    req_time for req_time in self.user_requests[user_id]
                    if (now - req_time).total_seconds() < 3600
                ]
            else:
                self.user_requests[user_id] = []
            
            # Verificar límite (1000 requests por hora para usuarios autenticados)
            if len(self.user_requests[user_id]) > 1000:
                security_logger.warning(
                    f"RATE_LIMIT_EXCEEDED: User {request.user.username} "
                    f"exceeded 1000 requests/hour"
                )
                # En producción, retornar 429 Too Many Requests
            
            # Registrar request actual
            self.user_requests[user_id].append(now)
        
        return None