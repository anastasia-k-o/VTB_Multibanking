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
    path('payments/', views.PaymentListCreateView.as_view(), name='payments'),
    path('payment-templates/', views.PaymentTemplateListCreateView.as_view(), name='payment-templates'),
    path('products/', views.ProductListView.as_view(), name='products'),
    path('user-products/', views.UserProductListCreateView.as_view(), name='user-products'),
    path('pockets/', views.PocketListCreateView.as_view(), name='pockets'),
    path('pockets/<int:pk>/', views.PocketDetailView.as_view(), name='pocket-detail'),
    path('pockets/<int:pocket_id>/transactions/', views.PocketTransactionListView.as_view(), name='pocket-transactions'),
    path('alerts/', views.PocketAlertListView.as_view(), name='alerts'),
]