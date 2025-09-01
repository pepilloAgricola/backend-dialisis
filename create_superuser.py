#!/usr/bin/env python
import os
import django

# Configurar Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'dialisisPERITONEAL.settings')
django.setup()

from users.models import CustomUser

# Crear superusuario
try:
    if not CustomUser.objects.filter(username='admin').exists():
        user = CustomUser.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='admin123',
            role='doctora'
        )
        print(f"Superusuario creado exitosamente: {user.username}")
    else:
        print("El superusuario 'admin' ya existe")
except Exception as e:
    print(f"Error al crear superusuario: {e}")