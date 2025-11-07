from django.urls import path
from . import views

# from django.urls import path
# from . import views
#
# # urlpatterns = [
# #     path('', views.dashboard, name='dashboard'),
# #     path('setup/', views.setup_credentials, name='setup_credentials'),
# #     path('clear/', views.clear_credentials, name='clear_credentials'),
# #     path('api/data/', views.api_financial_data, name='api_financial_data'),
# #     # НЕ добавляй сюда login/logout - они уже в главном urls.py
# # ]
# urlpatterns = [
#     path('', views.dashboard, name='dashboard'),
#     path('login/', views.simple_login, name='login'),
#     path('logout/', views.simple_logout, name='logout'),
#     path('setup/', views.setup_credentials, name='setup_credentials'),
#     path('clear/', views.clear_credentials, name='clear_credentials'),
#     path('api/data/', views.api_financial_data, name='api_financial_data'),
# ]

# from django.urls import path, include
# from rest_framework.routers import DefaultRouter
# from . import views
#
# router = DefaultRouter()
# router.register(r'accounts', views.AccountViewSet)
# router.register(r'transactions', views.TransactionViewSet)
# router.register(r'consents', views.ConsentViewSet)
#
# urlpatterns = [
#     path('', include(router.urls)),
#     path('financial-summary/', views.financial_summary, name='financial-summary'),
#
#     # HTML страницы
#     path('home/', views.home, name='home'),
#     path('accounts/', views.accounts_page, name='accounts-page'),
#     path('transactions/', views.transactions_page, name='transactions-page'),
#     path('consents/', views.consents_page, name='consents-page'),
# ]

# from django.urls import path, include
# from rest_framework.routers import DefaultRouter
# from django.contrib.auth import views as auth_views
# from multibanking.main import views as main_views
# from . import views
#
# router = DefaultRouter()
# router.register(r'accounts', views.AccountViewSet, basename='account')
# router.register(r'transactions', views.TransactionViewSet, basename='transaction')
# router.register(r'consents', views.ConsentViewSet, basename='consent')
#
# urlpatterns = [
#     # API routes
#     path('api/', include(router.urls)),
#     path('api/financial-summary/', views.financial_summary, name='financial-summary'),
#
#     path('accounts/login/', auth_views.LoginView.as_view(template_name='main/login.html'), name='login'),
#     path('accounts/logout/', auth_views.LogoutView.as_view(next_page='/'), name='logout'),
#     path('accounts/register/', main_views.register, name='register'),
#
#     path('home/', views.home, name='home'),
#     path('accounts/', views.accounts_page, name='accounts-page'),
#     path('transactions/', views.transactions_page, name='transactions-page'),
#     path('consents/', views.consents_page, name='consents-page'),
#
#     # Добавляем путь для корня
#     path('', views.home, name='root'),
# ]

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()

urlpatterns = [
    path('auth/register/', views.RegisterView.as_view(), name='register'),
    path('auth/login/', views.LoginView.as_view(), name='login'),
    path('auth/logout/', views.LogoutView.as_view(), name='logout'),

    path('dashboard/', views.DashboardView.as_view(), name='dashboard'),
    path('sync/', views.sync_data, name='sync-data'),

    path('connections/', views.BankConnectionListCreateView.as_view(), name='bank-connections'),
    path('accounts/', views.AccountListView.as_view(), name='accounts'),
    path('accounts/<int:pk>/', views.AccountDetailView.as_view(), name='account-detail'),
    path('transactions/', views.TransactionListView.as_view(), name='transactions'),
    path('consents/', views.ConsentListView.as_view(), name='consents'),
]