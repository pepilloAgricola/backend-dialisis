from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import DiaBalanceViewSet, IntercambioViewSet

router = DefaultRouter()
router.register(r'dias', DiaBalanceViewSet, basename='diabalance')
router.register(r'intercambios', IntercambioViewSet, basename='intercambio')

urlpatterns = [
    path('', include(router.urls)),
    # Los endpoints adicionales se registran automáticamente:
    # /api/dias/estadisticas/
    # /api/dias/alertas/
    # /api/intercambios/criticos/
    # /api/intercambios/estadisticas_balance/
]
