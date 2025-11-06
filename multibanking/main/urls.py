from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('setup/', views.setup_credentials, name='setup_credentials'),
    path('clear/', views.clear_credentials, name='clear_credentials'),
    path('api/data/', views.api_financial_data, name='api_financial_data'),
]