from django.contrib import admin
from django.urls import path, include
from django.shortcuts import redirect

def redirect_to_dashboard(request):
    return redirect('/api/dashboard/')

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('main.urls')),  # Все API маршруты
    path('', redirect_to_dashboard),  # Редирект с корня на дашборд
]