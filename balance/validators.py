from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import date, timedelta
import logging

medical_logger = logging.getLogger('balance')

class MedicalValidators:
    """
    Validadores médicos especializados para diálisis peritoneal
    """
    
    # Rangos médicos seguros
    INFUSION_MIN = 500
    INFUSION_MAX = 3000
    DRENAJE_MIN = 0
    DRENAJE_MAX = 4000
    
    # Límites de balance críticos
    BALANCE_CRITICO_NEGATIVO = -500
    BALANCE_CRITICO_POSITIVO = 1000
    BALANCE_ALERTA_NEGATIVO = -200
    BALANCE_ALERTA_POSITIVO = 500
    
    # Límites de eficiencia de ultrafiltración
    EFICIENCIA_MIN = -40  # % (pérdida máxima aceptable)
    EFICIENCIA_MAX = 75   # % (ganancia máxima aceptable)
    
    @staticmethod
    def validate_infusion_volume(value):
        """Validar volumen de infusión"""
        if value is None:
            return
            
        if value < MedicalValidators.INFUSION_MIN:
            raise ValidationError(
                f'El volumen de infusión ({value}ml) es muy bajo. '
                f'Mínimo recomendado: {MedicalValidators.INFUSION_MIN}ml'
            )
        
        if value > MedicalValidators.INFUSION_MAX:
            raise ValidationError(
                f'El volumen de infusión ({value}ml) es muy alto. '
                f'Máximo recomendado: {MedicalValidators.INFUSION_MAX}ml'
            )
    
    @staticmethod
    def validate_drenaje_volume(value):
        """Validar volumen de drenaje"""
        if value is None:
            return
            
        if value < MedicalValidators.DRENAJE_MIN:
            raise ValidationError(
                f'El volumen de drenaje ({value}ml) no puede ser negativo'
            )
        
        if value > MedicalValidators.DRENAJE_MAX:
            raise ValidationError(
                f'El volumen de drenaje ({value}ml) es extremadamente alto. '
                f'Máximo esperado: {MedicalValidators.DRENAJE_MAX}ml. '
                'Verificar medición.'
            )
    
    @staticmethod
    def validate_balance_safety(infusion, drenaje):
        """Validar seguridad del balance"""
        if infusion is None or drenaje is None:
            return
        
        balance = drenaje - infusion
        
        if balance <= MedicalValidators.BALANCE_CRITICO_NEGATIVO:
            raise ValidationError(
                f'Balance crítico negativo ({balance}ml). '
                'Indica posible deshidratación severa. '
                'Requiere evaluación médica inmediata.'
            )
        
        if balance >= MedicalValidators.BALANCE_CRITICO_POSITIVO:
            raise ValidationError(
                f'Balance crítico positivo ({balance}ml). '
                'Indica posible sobrecarga de líquidos. '
                'Requiere evaluación médica inmediata.'
            )
    
    @staticmethod
    def validate_eficiencia_ultrafiltracion(infusion, drenaje):
        """Validar eficiencia de ultrafiltración"""
        if not infusion or not drenaje:
            return
        
        balance = drenaje - infusion
        eficiencia = (balance / infusion) * 100
        
        if eficiencia < MedicalValidators.EFICIENCIA_MIN:
            medical_logger.warning(
                f'Eficiencia de ultrafiltración muy baja: {eficiencia:.1f}% '
                f'(balance: {balance}ml, infusión: {infusion}ml)'
            )
        
        if eficiencia > MedicalValidators.EFICIENCIA_MAX:
            medical_logger.warning(
                f'Eficiencia de ultrafiltración muy alta: {eficiencia:.1f}% '
                f'(balance: {balance}ml, infusión: {infusion}ml)'
            )
    
    @staticmethod
    def validate_intercambio_frequency(dia_balance, hora_nueva):
        """Validar frecuencia de intercambios"""
        if not hora_nueva:
            return
        
        # Obtener intercambios del mismo día
        intercambios_existentes = dia_balance.intercambios.filter(
            hora__isnull=False
        ).order_by('hora')
        
        # Verificar intervalo mínimo entre intercambios (2 horas)
        for intercambio in intercambios_existentes:
            if intercambio.hora:
                # Convertir a datetime para comparar
                hora_existente = timezone.datetime.combine(
                    dia_balance.fecha, intercambio.hora
                )
                hora_nueva_dt = timezone.datetime.combine(
                    dia_balance.fecha, hora_nueva
                )
                
                diferencia = abs((hora_nueva_dt - hora_existente).total_seconds())
                if diferencia < 7200:  # 2 horas en segundos
                    raise ValidationError(
                        f'Intervalo muy corto entre intercambios. '
                        f'Mínimo recomendado: 2 horas. '
                        f'Intercambio existente a las {intercambio.hora}'
                    )
        
        # Verificar máximo de intercambios por día (6)
        if intercambios_existentes.count() >= 6:
            raise ValidationError(
                'Máximo 6 intercambios por día. '
                'Consultar con el equipo médico para más intercambios.'
            )
    
    @staticmethod
    def validate_bolsa_concentration_pattern(dia_balance, nueva_bolsa):
        """Validar patrón de concentraciones de bolsa"""
        intercambios = dia_balance.intercambios.all().order_by('hora')
        
        # Contar uso de concentraciones altas (4.2%)
        concentraciones_altas = intercambios.filter(bolsa=4.2).count()
        if nueva_bolsa == 4.2:
            concentraciones_altas += 1
        
        if concentraciones_altas > 2:
            medical_logger.warning(
                f'Uso frecuente de concentración alta (4.2%) - '
                f'{concentraciones_altas} veces en el día {dia_balance.fecha}'
            )
    
    @staticmethod
    def validate_daily_balance_trend(usuario, nueva_fecha, nuevo_balance):
        """Validar tendencia de balance diario"""
        # Obtener últimos 7 días
        fecha_inicio = nueva_fecha - timedelta(days=7)
        
        from .models import DiaBalance
        dias_recientes = DiaBalance.objects.filter(
            usuario=usuario,
            fecha__gte=fecha_inicio,
            fecha__lt=nueva_fecha
        ).order_by('-fecha')[:7]
        
        if dias_recientes.count() >= 3:
            # Verificar tendencia negativa consistente
            balances_negativos = sum(1 for dia in dias_recientes if dia.balance_total < -200)
            
            if balances_negativos >= 3 and nuevo_balance < -200:
                medical_logger.warning(
                    f'Tendencia de balances negativos para usuario {usuario.username}: '
                    f'{balances_negativos} días con balance < -200ml en la última semana'
                )
            
            # Verificar cambios bruscos
            if dias_recientes.exists():
                ultimo_balance = dias_recientes.first().balance_total
                cambio = abs(nuevo_balance - ultimo_balance)
                
                if cambio > 1000:
                    medical_logger.warning(
                        f'Cambio brusco en balance diario para {usuario.username}: '
                        f'de {ultimo_balance}ml a {nuevo_balance}ml '
                        f'(cambio: {cambio}ml)'
                    )

class BusinessRules:
    """
    Reglas de negocio para el sistema de diálisis peritoneal
    """
    
    @staticmethod
    def can_modify_old_record(fecha_registro, user_role):
        """Determinar si se puede modificar un registro antiguo"""
        dias_transcurridos = (date.today() - fecha_registro).days
        
        # Pacientes: solo pueden modificar registros de hasta 2 días
        if user_role == 'paciente' and dias_transcurridos > 2:
            return False, "Los pacientes solo pueden modificar registros de hasta 2 días"
        
        # Enfermeras: hasta 7 días
        if user_role == 'enfermera' and dias_transcurridos > 7:
            return False, "Las enfermeras solo pueden modificar registros de hasta 7 días"
        
        # Doctoras: hasta 30 días
        if user_role == 'doctora' and dias_transcurridos > 30:
            return False, "Solo se pueden modificar registros de hasta 30 días"
        
        return True, ""
    
    @staticmethod
    def requires_medical_approval(balance_total):
        """Determinar si un balance requiere aprobación médica"""
        return (balance_total <= MedicalValidators.BALANCE_CRITICO_NEGATIVO or 
                balance_total >= MedicalValidators.BALANCE_CRITICO_POSITIVO)
    
    @staticmethod
    def get_recommended_action(balance_total):
        """Obtener acción recomendada basada en el balance"""
        if balance_total <= MedicalValidators.BALANCE_CRITICO_NEGATIVO:
            return {
                'level': 'critical',
                'action': 'Contactar inmediatamente al equipo médico. Posible deshidratación.',
                'priority': 'urgent'
            }
        
        if balance_total >= MedicalValidators.BALANCE_CRITICO_POSITIVO:
            return {
                'level': 'critical', 
                'action': 'Contactar inmediatamente al equipo médico. Posible sobrecarga.',
                'priority': 'urgent'
            }
        
        if balance_total <= MedicalValidators.BALANCE_ALERTA_NEGATIVO:
            return {
                'level': 'warning',
                'action': 'Monitorear hidratación. Considerar ajuste en próximo intercambio.',
                'priority': 'medium'
            }
        
        if balance_total >= MedicalValidators.BALANCE_ALERTA_POSITIVO:
            return {
                'level': 'warning',
                'action': 'Monitorear retención de líquidos. Evaluar concentración de bolsa.',
                'priority': 'medium'
            }
        
        return {
            'level': 'normal',
            'action': 'Balance dentro de rangos normales. Continuar tratamiento.',
            'priority': 'low'
        }
    
    @staticmethod
    def calculate_weekly_targets(usuario):
        """Calcular objetivos semanales para el usuario"""
        from .models import DiaBalance
        from django.db.models import Avg, Sum
        
        # Obtener datos de las últimas 4 semanas
        fecha_inicio = date.today() - timedelta(weeks=4)
        
        from django.db import models
        
        stats = DiaBalance.objects.filter(
            usuario=usuario,
            fecha__gte=fecha_inicio
        ).aggregate(
            balance_promedio=models.Avg('balance_total'),
            balance_total_acumulado=models.Sum('balance_total'),
            total_dias=models.Count('id')
        )
        
        balance_promedio = stats['balance_promedio'] or 0
        
        # Objetivos basados en el historial
        if balance_promedio < -100:
            objetivo_semanal = "Mejorar balance hídrico, objetivo: > -100ml/día"
        elif balance_promedio > 300:
            objetivo_semanal = "Reducir retención de líquidos, objetivo: < 300ml/día"
        else:
            objetivo_semanal = "Mantener balance actual, rango objetivo: -100 a 300ml/día"
        
        return {
            'balance_promedio_historico': round(balance_promedio, 1),
            'objetivo_semanal': objetivo_semanal,
            'dias_registrados': stats['total_dias'],
            'balance_acumulado': stats['balance_total_acumulado'] or 0
        }