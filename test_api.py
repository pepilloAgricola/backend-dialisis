#!/usr/bin/env python
"""
Script de ejemplo para probar la API con autenticación JWT
"""
import requests
import json

# URL base de la API
BASE_URL = "http://127.0.0.1:8000"

def login_and_get_token():
    """Obtener token JWT haciendo login"""
    login_url = f"{BASE_URL}/api/users/login/"
    
    # Credenciales del superusuario que creamos
    credentials = {
        "username": "admin",
        "password": "admin123"
    }
    
    try:
        response = requests.post(login_url, json=credentials)
        if response.status_code == 200:
            tokens = response.json()
            print("✅ Login exitoso!")
            print(f"Access Token: {tokens['access'][:50]}...")
            return tokens['access']
        else:
            print(f"❌ Error en login: {response.status_code}")
            print(response.text)
            return None
    except requests.exceptions.ConnectionError:
        print("❌ Error: No se puede conectar al servidor. ¿Está ejecutándose?")
        return None

def test_protected_endpoint(token):
    """Probar un endpoint protegido con el token"""
    api_url = f"{BASE_URL}/api/dias/"
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    try:
        response = requests.get(api_url, headers=headers)
        if response.status_code == 200:
            print("✅ Acceso exitoso a endpoint protegido!")
            data = response.json()
            print(f"Respuesta: {json.dumps(data, indent=2)}")
        else:
            print(f"❌ Error al acceder al endpoint: {response.status_code}")
            print(response.text)
    except requests.exceptions.ConnectionError:
        print("❌ Error: No se puede conectar al servidor.")

if __name__ == "__main__":
    print("🔐 Probando autenticación JWT...")
    print("=" * 50)
    
    # Paso 1: Obtener token
    token = login_and_get_token()
    
    if token:
        print("\n📡 Probando endpoint protegido...")
        print("=" * 50)
        # Paso 2: Usar token para acceder a endpoint protegido
        test_protected_endpoint(token)
    
    print("\n📋 Instrucciones:")
    print("1. Asegúrate de que el servidor esté ejecutándose: python manage.py runserver")
    print("2. Usa las credenciales: username='admin', password='admin123'")
    print("3. Incluye el header: Authorization: Bearer <token>")