from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from django.utils.safestring import mark_safe
from .models import DiaBalance, Intercambio

class IntercambioInline(admin.TabularInline):
    model = Intercambio
    extra = 1
    readonly_fields = ('balance', 'estado', 'creado_en', 'creado_por')
    fields = ('bolsa', 'infusion', 'drenaje', 'hora', 'notas', 'balance', 'estado', 'creado_por')
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related('creado_por')
    
    def has_add_permission(self, request, obj=None):
        # Solo permitir agregar intercambios si el DiaBalance ya existe
        return obj is not None

@admin.register(DiaBalance)
class DiaBalanceAdmin(admin.ModelAdmin):
    list_display = (
        'fecha',
        'usuario',
        'balance_total',
        'get_balance_status_display',
        'total_intercambios',
        'creado_por',
        'actualizado_en'
    )
    list_filter = (
        'fecha',
        'usuario__role',
        'creado_por',
        # ('balance_total', admin.RangeNumericFilter)  # Comentado temporalmente - requiere django-admin-rangefilter
    )
    search_fields = ('usuario__username', 'observaciones')
    readonly_fields = (
        'fecha',
        'balance_total',
        'get_balance_status_display',
        'creado_en',
        'actualizado_en',
        'total_intercambios'
    )
    inlines = [IntercambioInline]
    date_hierarchy = 'fecha'
    
    fieldsets = (
        ('Información Principal', {
            'fields': ('usuario', 'observaciones')
        }),
        ('Balance y Estado', {
            'fields': ('balance_total', 'get_balance_status_display', 'total_intercambios'),
            'classes': ('collapse',)
        }),
        ('Auditoría', {
            'fields': ('fecha', 'creado_por', 'creado_en', 'actualizado_en'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'usuario', 'creado_por'
        ).prefetch_related('intercambios')
    
    def get_balance_status_display(self, obj):
        status = obj.get_balance_status()
        colors = {
            'normal': 'green',
            'alerta': 'orange',
            'critico_negativo': 'red',
            'critico_positivo': 'red'
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            colors.get(status, 'black'),
            status.replace('_', ' ').title()
        )
    get_balance_status_display.short_description = 'Estado del Balance'
    
    def total_intercambios(self, obj):
        if obj.pk is None:
            return "N/A (Guardar primero)"
        count = obj.intercambios.count()
        if count == 0:
            return format_html('<span style="color: red;">Sin intercambios</span>')
        return count
    total_intercambios.short_description = 'Total Intercambios'
    
    def save_model(self, request, obj, form, change):
        if not change:  # Solo al crear
            obj.creado_por = request.user
        super().save_model(request, obj, form, change)

@admin.register(Intercambio)
class IntercambioAdmin(admin.ModelAdmin):
    list_display = (
        'dia',
        'get_usuario',
        'bolsa',
        'infusion',
        'drenaje',
        'balance',
        'get_estado_display',
        'hora',
        'creado_por'
    )
    list_filter = (
        'estado',
        'bolsa',
        'dia__fecha',
        'dia__usuario__role',
        'creado_por',
        # ('balance', admin.RangeNumericFilter)  # Comentado temporalmente - requiere django-admin-rangefilter
    )
    search_fields = (
        'dia__usuario__username',
        'notas',
        'dia__observaciones'
    )
    readonly_fields = (
        'balance',
        'estado',
        'get_eficiencia_display',
        'get_is_balance_critico_display',
        'creado_en',
        'actualizado_en'
    )
    date_hierarchy = 'dia__fecha'
    
    fieldsets = (
        ('Información del Intercambio', {
            'fields': ('dia', 'bolsa', 'infusion', 'drenaje', 'hora', 'notas')
        }),
        ('Resultados Calculados', {
            'fields': ('balance', 'estado', 'get_eficiencia_display', 'get_is_balance_critico_display'),
            'classes': ('collapse',)
        }),
        ('Auditoría', {
            'fields': ('creado_por', 'creado_en', 'actualizado_en'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        return super().get_queryset(request).select_related(
            'dia', 'dia__usuario', 'creado_por'
        )
    
    def get_usuario(self, obj):
        if obj.dia and obj.dia.usuario:
            return obj.dia.usuario.username
        return "N/A"
    get_usuario.short_description = 'Usuario'
    get_usuario.admin_order_field = 'dia__usuario__username'
    
    def get_estado_display(self, obj):
        if not hasattr(obj, 'estado') or obj.estado is None:
            return 'N/A'
        colors = {
            'normal': 'green',
            'alerta': 'orange',
            'critico': 'red'
        }
        return format_html(
            '<span style="color: {}; font-weight: bold;">{}</span>',
            colors.get(obj.estado, 'black'),
            obj.get_estado_display()
        )
    get_estado_display.short_description = 'Estado'
    
    def get_eficiencia_display(self, obj):
        try:
            eficiencia = obj.get_eficiencia_ultrafiltracion()
            if eficiencia is None:
                return 'N/A'
            return f"{eficiencia:.1f}%"
        except:
            return 'N/A'
    get_eficiencia_display.short_description = 'Eficiencia UF'
    
    def get_is_balance_critico_display(self, obj):
        try:
            if obj.pk is None:
                return 'N/A'
            return 'Sí' if obj.is_balance_critico() else 'No'
        except:
            return 'N/A'
    get_is_balance_critico_display.short_description = 'Balance Crítico'
    
    def save_model(self, request, obj, form, change):
        if not change:  # Solo al crear
            obj.creado_por = request.user
        super().save_model(request, obj, form, change)

# Personalización del admin site
admin.site.site_header = "Administración - Diálisis Peritoneal"
admin.site.site_title = "Admin Diálisis"
admin.site.index_title = "Panel de Control Médico"
