from django.shortcuts import render
from rest_framework import viewsets, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
# from django_filters.rest_framework import DjangoFilterBackend  # Comentado temporalmente
from django.db.models import Q, Count, Avg, Sum, Min, Max
from django.db import models
from datetime import date, timedelta

from .models import DiaBalance, Intercambio
from .serializers import (
    DiaBalanceSerializer,
    IntercambioSerializer,
    DiaBalanceListSerializer,
    IntercambioCreateSerializer
)
from .permissions import IsOwnerOrMedicalStaff, IsMedicalStaff, IsPatientOwner

class DiaBalanceViewSet(viewsets.ModelViewSet):
    serializer_class = DiaBalanceSerializer
    permission_classes = [IsAuthenticated, IsOwnerOrMedicalStaff]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]  # DjangoFilterBackend comentado temporalmente
    filterset_fields = ['fecha', 'usuario', 'balance_total']
    search_fields = ['observaciones']
    ordering_fields = ['fecha', 'balance_total', 'creado_en']
    ordering = ['-fecha']

    def get_queryset(self):
        """Filtrar queryset basado en el rol del usuario"""
        user = self.request.user
        
        if user.is_superuser or user.role in ['doctora', 'enfermera']:
            # Personal médico ve todos los registros
            queryset = DiaBalance.objects.all()
        else:
            # Pacientes solo ven sus propios registros
            queryset = DiaBalance.objects.filter(usuario=user)
        
        # Optimizar consultas
        return queryset.select_related('usuario', 'creado_por').prefetch_related('intercambios')

    def get_serializer_class(self):
        """Usar serializer optimizado para listados"""
        if self.action == 'list':
            return DiaBalanceListSerializer
        return DiaBalanceSerializer

    def perform_create(self, serializer):
        """Asignar usuario automáticamente al crear"""
        user = self.request.user
        
        # Si es paciente, asignar automáticamente como su registro
        if user.role == 'paciente':
            serializer.save(usuario=user, creado_por=user)
        else:
            # Personal médico debe especificar el usuario
            serializer.save(creado_por=user)

    @action(detail=False, methods=['get'])
    def estadisticas(self, request):
        """Endpoint para estadísticas generales"""
        user = request.user
        
        # Filtrar datos según permisos
        if user.role == 'paciente':
            queryset = DiaBalance.objects.filter(usuario=user)
        else:
            queryset = DiaBalance.objects.all()
        
        # Calcular estadísticas
        stats = queryset.aggregate(
            total_dias=Count('id'),
            balance_promedio=Avg('balance_total'),
            balance_total_acumulado=Sum('balance_total')
        )
        
        # Estadísticas por período
        hoy = date.today()
        ultima_semana = queryset.filter(fecha__gte=hoy - timedelta(days=7))
        ultimo_mes = queryset.filter(fecha__gte=hoy - timedelta(days=30))
        
        stats.update({
            'ultima_semana': {
                'total_dias': ultima_semana.count(),
                'balance_promedio': ultima_semana.aggregate(avg=Avg('balance_total'))['avg'] or 0
            },
            'ultimo_mes': {
                'total_dias': ultimo_mes.count(),
                'balance_promedio': ultimo_mes.aggregate(avg=Avg('balance_total'))['avg'] or 0
            }
        })
        
        return Response(stats)

    @action(detail=False, methods=['get'])
    def alertas(self, request):
        """Endpoint para obtener días con alertas"""
        user = request.user
        
        if user.role == 'paciente':
            queryset = DiaBalance.objects.filter(usuario=user)
        else:
            queryset = DiaBalance.objects.all()
        
        # Días con balances críticos
        dias_criticos = []
        for dia in queryset.filter(
            Q(balance_total__lt=-500) | Q(balance_total__gt=1000)
        ).order_by('-fecha')[:10]:
            dias_criticos.append({
                'id': dia.id,
                'fecha': dia.fecha,
                'usuario': dia.usuario.username,
                'balance_total': dia.balance_total,
                'status': dia.get_balance_status(),
                'total_intercambios': dia.intercambios.count()
            })
        
        return Response({
            'dias_criticos': dias_criticos,
            'total_alertas': len(dias_criticos)
        })

class IntercambioViewSet(viewsets.ModelViewSet):
    serializer_class = IntercambioSerializer
    permission_classes = [IsAuthenticated, IsPatientOwner]
    filter_backends = [filters.OrderingFilter]  # DjangoFilterBackend comentado temporalmente
    filterset_fields = ['dia', 'bolsa', 'estado', 'dia__usuario']
    ordering_fields = ['hora', 'creado_en', 'balance']
    ordering = ['hora']

    def get_queryset(self):
        """Filtrar intercambios basado en permisos"""
        user = self.request.user
        
        if user.is_superuser or user.role in ['doctora', 'enfermera']:
            # Personal médico ve todos los intercambios
            queryset = Intercambio.objects.all()
        else:
            # Pacientes solo ven sus propios intercambios
            queryset = Intercambio.objects.filter(dia__usuario=user)
        
        return queryset.select_related('dia', 'dia__usuario', 'creado_por')

    def get_serializer_class(self):
        """Usar serializer específico para creación"""
        if self.action == 'create':
            return IntercambioCreateSerializer
        return IntercambioSerializer

    def perform_create(self, serializer):
        """Validaciones adicionales al crear intercambio"""
        serializer.save(creado_por=self.request.user)

    @action(detail=False, methods=['get'])
    def criticos(self, request):
        """Endpoint para intercambios críticos"""
        user = request.user
        
        if user.role == 'paciente':
            queryset = Intercambio.objects.filter(dia__usuario=user)
        else:
            queryset = Intercambio.objects.all()
        
        intercambios_criticos = queryset.filter(estado='critico').order_by('-creado_en')[:20]
        
        serializer = self.get_serializer(intercambios_criticos, many=True)
        return Response({
            'intercambios_criticos': serializer.data,
            'total': intercambios_criticos.count()
        })

    @action(detail=False, methods=['get'])
    def estadisticas_balance(self, request):
        """Estadísticas de balances de intercambios"""
        user = request.user
        
        if user.role == 'paciente':
            queryset = Intercambio.objects.filter(dia__usuario=user)
        else:
            queryset = Intercambio.objects.all()
        
        stats = queryset.aggregate(
            total_intercambios=Count('id'),
            balance_promedio=Avg('balance'),
            balance_minimo=Min('balance'),
            balance_maximo=Max('balance')
        )
        
        # Distribución por estado
        estados = queryset.values('estado').annotate(
            count=Count('id')
        ).order_by('estado')
        
        stats['distribucion_estados'] = list(estados)
        
        return Response(stats)
