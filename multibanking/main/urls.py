from django.urls import path
from . import views

from django.urls import path
from . import views

# urlpatterns = [
#     path('', views.dashboard, name='dashboard'),
#     path('setup/', views.setup_credentials, name='setup_credentials'),
#     path('clear/', views.clear_credentials, name='clear_credentials'),
#     path('api/data/', views.api_financial_data, name='api_financial_data'),
#     # НЕ добавляй сюда login/logout - они уже в главном urls.py
# ]
urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('login/', views.simple_login, name='login'),
    path('logout/', views.simple_logout, name='logout'),
    path('setup/', views.setup_credentials, name='setup_credentials'),
    path('clear/', views.clear_credentials, name='clear_credentials'),
    path('api/data/', views.api_financial_data, name='api_financial_data'),
]