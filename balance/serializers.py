from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import DiaBalance, Intercambio
from .validators import MedicalValidators, BusinessRules

User = get_user_model()

class IntercambioSerializer(serializers.ModelSerializer):
    eficiencia_ultrafiltracion = serializers.SerializerMethodField()
    is_balance_critico = serializers.SerializerMethodField()
    creado_por_username = serializers.CharField(source='creado_por.username', read_only=True)
    recommended_action = serializers.SerializerMethodField()
    medical_alerts = serializers.SerializerMethodField()
    
    class Meta:
        model = Intercambio
        fields = '__all__'
        read_only_fields = ('balance', 'estado', 'creado_en', 'actualizado_en', 'creado_por')
    
    def get_eficiencia_ultrafiltracion(self, obj):
        return obj.get_eficiencia_ultrafiltracion()
    
    def get_is_balance_critico(self, obj):
        return obj.is_balance_critico()
    
    def get_recommended_action(self, obj):
        return obj.get_recommended_action()
    
    def get_medical_alerts(self, obj):
        return obj.get_medical_alerts()
    
    def validate(self, data):
        """Validaciones médicas usando los validadores especializados"""
        infusion = data.get('infusion')
        drenaje = data.get('drenaje')
        hora = data.get('hora')
        bolsa = data.get('bolsa')
        dia = data.get('dia')
        
        # Usar validadores médicos especializados
        try:
            MedicalValidators.validate_infusion_volume(infusion)
            MedicalValidators.validate_drenaje_volume(drenaje)
            MedicalValidators.validate_balance_safety(infusion, drenaje)
            MedicalValidators.validate_eficiencia_ultrafiltracion(infusion, drenaje)
            
            # Validaciones que requieren el día
            if dia:
                if hora:
                    MedicalValidators.validate_intercambio_frequency(dia, hora)
                if bolsa:
                    MedicalValidators.validate_bolsa_concentration_pattern(dia, bolsa)
                    
        except ValidationError as e:
            raise serializers.ValidationError(str(e))
        
        return data
    
    def create(self, validated_data):
        # Asignar el usuario que crea el intercambio
        validated_data['creado_por'] = self.context['request'].user
        return super().create(validated_data)

class DiaBalanceSerializer(serializers.ModelSerializer):
    intercambios = IntercambioSerializer(many=True, read_only=True)
    balance_status = serializers.SerializerMethodField()
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    creado_por_username = serializers.CharField(source='creado_por.username', read_only=True)
    total_intercambios = serializers.SerializerMethodField()
    recommended_action = serializers.SerializerMethodField()
    requires_medical_approval = serializers.SerializerMethodField()
    weekly_targets = serializers.SerializerMethodField()
    
    class Meta:
        model = DiaBalance
        fields = '__all__'
        read_only_fields = ('balance_total', 'creado_en', 'actualizado_en', 'creado_por', 'fecha')
    
    def get_balance_status(self, obj):
        return obj.get_balance_status()
    
    def get_total_intercambios(self, obj):
        return obj.intercambios.count()
    
    def get_recommended_action(self, obj):
        return obj.get_recommended_action()
    
    def get_requires_medical_approval(self, obj):
        return obj.requires_medical_approval()
    
    def get_weekly_targets(self, obj):
        return obj.get_weekly_targets()
    
    def validate(self, data):
        """Validaciones de seguridad y médicas para días de balance"""
        request = self.context.get('request')
        
        # Solo permitir que los pacientes creen sus propios registros
        if request and request.user.role == 'paciente':
            data['usuario'] = request.user
        
        # Validar permisos para modificar registros antiguos
        if self.instance and self.instance.fecha and request:
            can_modify, message = BusinessRules.can_modify_old_record(
                self.instance.fecha, request.user.role
            )
            if not can_modify:
                raise serializers.ValidationError(message)
        
        return data
    
    def create(self, validated_data):
        # Asignar el usuario que crea el día
        request = self.context.get('request')
        if request:
            validated_data['creado_por'] = request.user
            
            # Si no se especifica usuario y es un paciente, asignar automáticamente
            if 'usuario' not in validated_data and request.user.role == 'paciente':
                validated_data['usuario'] = request.user
        
        return super().create(validated_data)

class DiaBalanceListSerializer(serializers.ModelSerializer):
    """Serializer optimizado para listados"""
    balance_status = serializers.SerializerMethodField()
    usuario_username = serializers.CharField(source='usuario.username', read_only=True)
    total_intercambios = serializers.SerializerMethodField()
    
    class Meta:
        model = DiaBalance
        fields = ['id', 'fecha', 'balance_total', 'balance_status', 'usuario_username', 'total_intercambios', 'observaciones']
    
    def get_balance_status(self, obj):
        return obj.get_balance_status()
    
    def get_total_intercambios(self, obj):
        return obj.intercambios.count()

class IntercambioCreateSerializer(serializers.ModelSerializer):
    """Serializer específico para crear intercambios con validaciones estrictas"""
    
    class Meta:
        model = Intercambio
        fields = ['dia', 'bolsa', 'infusion', 'drenaje', 'hora', 'notas']
    
    def validate_dia(self, value):
        """Validar que el usuario tenga permisos sobre el día"""
        request = self.context.get('request')
        if request and request.user.role == 'paciente':
            if value.usuario != request.user:
                raise serializers.ValidationError(
                    "No tienes permisos para agregar intercambios a este día"
                )
        return value
    
    def create(self, validated_data):
        validated_data['creado_por'] = self.context['request'].user
        return super().create(validated_data)
