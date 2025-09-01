from django.db import models
from django.db.models import Sum
from django.contrib.auth import get_user_model
from django.core.validators import MinValueValidator, MaxValueValidator
from django.core.exceptions import ValidationError
from datetime import date, timedelta
from .validators import MedicalValidators, BusinessRules

User = get_user_model()

class DiaBalance(models.Model):
    usuario = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='dias_balance',
        help_text="Usuario al que pertenece este día de balance"
    )
    fecha = models.DateField(auto_now_add=True)
    observaciones = models.TextField(blank=True, null=True)
    balance_total = models.IntegerField(default=0)
    
    # Campos adicionales para seguridad y auditoría
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    creado_por = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dias_balance_creados',
        help_text="Usuario que creó este registro"
    )
    
    class Meta:
        ordering = ['-fecha']
        unique_together = ['usuario', 'fecha']
        verbose_name = "Día de Balance"
        verbose_name_plural = "Días de Balance"

    def clean(self):
        """Validaciones personalizadas"""
        super().clean()
        
        # No permitir fechas futuras
        if self.fecha and self.fecha > date.today():
            raise ValidationError("No se pueden crear registros para fechas futuras")
            
        # Validar modificación de registros antiguos según rol del usuario
        if hasattr(self, '_current_user') and self.fecha:
            can_modify, message = BusinessRules.can_modify_old_record(
                self.fecha, self._current_user.role
            )
            if not can_modify:
                raise ValidationError(message)
        
        # Validar tendencia de balance si hay usuario
        if hasattr(self, 'usuario') and self.usuario and self.fecha:
            MedicalValidators.validate_daily_balance_trend(
                self.usuario, self.fecha, self.balance_total
            )

    def actualizar_balance_total(self):
        """Actualiza el balance total basado en los intercambios"""
        total = self.intercambios.aggregate(suma=Sum('balance'))['suma'] or 0
        self.balance_total = total
        self.save(update_fields=['balance_total', 'actualizado_en'])

    def get_balance_status(self):
        """Retorna el estado del balance (normal, alerta, crítico)"""
        if self.balance_total <= MedicalValidators.BALANCE_CRITICO_NEGATIVO:
            return 'critico_negativo'
        elif self.balance_total >= MedicalValidators.BALANCE_CRITICO_POSITIVO:
            return 'critico_positivo'
        elif (self.balance_total <= MedicalValidators.BALANCE_ALERTA_NEGATIVO or
              self.balance_total >= MedicalValidators.BALANCE_ALERTA_POSITIVO):
            return 'alerta'
        return 'normal'
    
    def get_recommended_action(self):
        """Obtener acción recomendada basada en el balance"""
        return BusinessRules.get_recommended_action(self.balance_total)
    
    def requires_medical_approval(self):
        """Determinar si requiere aprobación médica"""
        return BusinessRules.requires_medical_approval(self.balance_total)
    
    def get_weekly_targets(self):
        """Obtener objetivos semanales para el usuario"""
        if self.usuario:
            return BusinessRules.calculate_weekly_targets(self.usuario)
        return None

    def __str__(self):
        return f"Balance del día {self.fecha} - {self.usuario.username}"


class Intercambio(models.Model):
    BOLSA_CHOICES = [
        (1.5, '1.5%'),
        (2.5, '2.5%'),
        (3.2, '3.2%'),
        (4.2, '4.2%'),
    ]
    
    ESTADO_CHOICES = [
        ('normal', 'Normal'),
        ('alerta', 'Alerta'),
        ('critico', 'Crítico'),
    ]

    dia = models.ForeignKey(DiaBalance, on_delete=models.CASCADE, related_name='intercambios')
    bolsa = models.FloatField(
        choices=BOLSA_CHOICES,
        help_text="Concentración de glucosa de la bolsa de diálisis"
    )
    infusion = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(500), MaxValueValidator(3000)],
        help_text="Volumen de infusión en ml (500-3000ml)"
    )
    drenaje = models.IntegerField(
        null=True,
        blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(4000)],
        help_text="Volumen de drenaje en ml (0-4000ml)"
    )
    balance = models.IntegerField(default=0, editable=False)
    hora = models.TimeField(blank=True, null=True)
    notas = models.TextField(blank=True, null=True)
    
    # Campos adicionales para seguridad y análisis
    estado = models.CharField(
        max_length=10,
        choices=ESTADO_CHOICES,
        default='normal',
        help_text="Estado del intercambio basado en valores médicos"
    )
    creado_en = models.DateTimeField(auto_now_add=True)
    actualizado_en = models.DateTimeField(auto_now=True)
    creado_por = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='intercambios_creados',
        help_text="Usuario que creó este intercambio"
    )
    
    class Meta:
        ordering = ['hora']
        verbose_name = "Intercambio"
        verbose_name_plural = "Intercambios"

    def clean(self):
        """Validaciones personalizadas médicas"""
        super().clean()
        
        # Solo hacer validaciones si tenemos los datos necesarios
        if self.infusion is not None:
            MedicalValidators.validate_infusion_volume(self.infusion)
        if self.drenaje is not None:
            MedicalValidators.validate_drenaje_volume(self.drenaje)
        if self.infusion is not None and self.drenaje is not None:
            MedicalValidators.validate_balance_safety(self.infusion, self.drenaje)
            MedicalValidators.validate_eficiencia_ultrafiltracion(self.infusion, self.drenaje)
        
        # Validaciones de frecuencia y patrones si hay día asociado
        if self.dia and self.dia.pk:
            if self.hora:
                MedicalValidators.validate_intercambio_frequency(self.dia, self.hora)
            
            if self.bolsa:
                MedicalValidators.validate_bolsa_concentration_pattern(self.dia, self.bolsa)

    def save(self, *args, **kwargs):
        # Calcula el balance si hay datos
        if self.drenaje is not None and self.infusion is not None:
            self.balance = self.drenaje - self.infusion
            
            # Determinar estado basado en los validadores médicos
            if self.balance <= MedicalValidators.BALANCE_CRITICO_NEGATIVO:
                self.estado = 'critico'
            elif self.balance >= MedicalValidators.BALANCE_CRITICO_POSITIVO:
                self.estado = 'critico'
            elif (self.balance <= MedicalValidators.BALANCE_ALERTA_NEGATIVO or
                  self.balance >= MedicalValidators.BALANCE_ALERTA_POSITIVO):
                self.estado = 'alerta'
            else:
                self.estado = 'normal'
        else:
            self.balance = 0
            self.estado = 'normal'
            
        super().save(*args, **kwargs)

        # Actualiza el balance total del día solo si el día existe y tiene pk
        if self.dia and self.dia.pk:
            self.dia.actualizar_balance_total()

    def get_eficiencia_ultrafiltracion(self):
        """Calcula la eficiencia de ultrafiltración"""
        if not self.infusion or not self.drenaje:
            return None
        return (self.balance / self.infusion) * 100

    def is_balance_critico(self):
        """Determina si el balance es crítico"""
        return (self.balance <= MedicalValidators.BALANCE_CRITICO_NEGATIVO or
                self.balance >= MedicalValidators.BALANCE_CRITICO_POSITIVO)
    
    def get_recommended_action(self):
        """Obtener acción recomendada para este intercambio"""
        return BusinessRules.get_recommended_action(self.balance)
    
    def get_medical_alerts(self):
        """Obtener alertas médicas para este intercambio"""
        alerts = []
        
        if self.is_balance_critico():
            alerts.append({
                'level': 'critical',
                'message': f'Balance crítico: {self.balance}ml',
                'action': 'Contactar equipo médico inmediatamente'
            })
        
        if self.infusion and self.drenaje:
            eficiencia = self.get_eficiencia_ultrafiltracion()
            if eficiencia and eficiencia < MedicalValidators.EFICIENCIA_MIN:
                alerts.append({
                    'level': 'warning',
                    'message': f'Eficiencia baja: {eficiencia:.1f}%',
                    'action': 'Revisar técnica de intercambio'
                })
            elif eficiencia and eficiencia > MedicalValidators.EFICIENCIA_MAX:
                alerts.append({
                    'level': 'warning',
                    'message': f'Eficiencia muy alta: {eficiencia:.1f}%',
                    'action': 'Verificar mediciones'
                })
        
        return alerts

    def __str__(self):
        return f"Intercambio {self.hora or ''} - Balance: {self.balance}ml ({self.estado})"
