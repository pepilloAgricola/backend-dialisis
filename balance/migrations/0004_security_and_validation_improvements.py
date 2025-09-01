# Generated manually for security and validation improvements

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.core.validators
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ('balance', '0003_alter_intercambio_balance'),
    ]

    operations = [
        # Añadir campos de usuario y auditoría a DiaBalance
        migrations.AddField(
            model_name='diabalance',
            name='usuario',
            field=models.ForeignKey(
                default=1,  # Temporal, se debe actualizar manualmente
                help_text='Usuario al que pertenece este día de balance',
                on_delete=django.db.models.deletion.CASCADE,
                related_name='dias_balance',
                to=settings.AUTH_USER_MODEL
            ),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='diabalance',
            name='creado_en',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='diabalance',
            name='actualizado_en',
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name='diabalance',
            name='creado_por',
            field=models.ForeignKey(
                blank=True,
                help_text='Usuario que creó este registro',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='dias_balance_creados',
                to=settings.AUTH_USER_MODEL
            ),
        ),
        
        # Mejorar campos de Intercambio
        migrations.AddField(
            model_name='intercambio',
            name='estado',
            field=models.CharField(
                choices=[('normal', 'Normal'), ('alerta', 'Alerta'), ('critico', 'Crítico')],
                default='normal',
                help_text='Estado del intercambio basado en valores médicos',
                max_length=10
            ),
        ),
        migrations.AddField(
            model_name='intercambio',
            name='creado_en',
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name='intercambio',
            name='actualizado_en',
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name='intercambio',
            name='creado_por',
            field=models.ForeignKey(
                blank=True,
                help_text='Usuario que creó este intercambio',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='intercambios_creados',
                to=settings.AUTH_USER_MODEL
            ),
        ),
        
        # Actualizar choices de bolsa para incluir 2.5%
        migrations.AlterField(
            model_name='intercambio',
            name='bolsa',
            field=models.FloatField(
                choices=[(1.5, '1.5%'), (2.5, '2.5%'), (3.2, '3.2%'), (4.2, '4.2%')],
                help_text='Concentración de glucosa de la bolsa de diálisis'
            ),
        ),
        
        # Añadir validadores a los campos de volumen
        migrations.AlterField(
            model_name='intercambio',
            name='infusion',
            field=models.IntegerField(
                blank=True,
                help_text='Volumen de infusión en ml (500-3000ml)',
                null=True,
                validators=[
                    django.core.validators.MinValueValidator(500),
                    django.core.validators.MaxValueValidator(3000)
                ]
            ),
        ),
        migrations.AlterField(
            model_name='intercambio',
            name='drenaje',
            field=models.IntegerField(
                blank=True,
                help_text='Volumen de drenaje en ml (0-4000ml)',
                null=True,
                validators=[
                    django.core.validators.MinValueValidator(0),
                    django.core.validators.MaxValueValidator(4000)
                ]
            ),
        ),
        
        # Añadir Meta options
        migrations.AlterModelOptions(
            name='diabalance',
            options={
                'ordering': ['-fecha'],
                'verbose_name': 'Día de Balance',
                'verbose_name_plural': 'Días de Balance'
            },
        ),
        migrations.AlterModelOptions(
            name='intercambio',
            options={
                'ordering': ['hora'],
                'verbose_name': 'Intercambio',
                'verbose_name_plural': 'Intercambios'
            },
        ),
        
        # Añadir constraint único para usuario-fecha
        migrations.AlterUniqueTogether(
            name='diabalance',
            unique_together={('usuario', 'fecha')},
        ),
    ]