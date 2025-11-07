from rest_framework import generics, status, permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import login, logout
from django.db.models import Sum, Q
from datetime import datetime, timedelta
from .models import User, BankConnection, Account, Transaction, Consent
from .serializers import (
    UserSerializer, RegisterSerializer, LoginSerializer,
    BankConnectionSerializer, AccountSerializer, TransactionSerializer,
    ConsentSerializer, DashboardSerializer
)
from .services import BankService


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        login(request, user)
        return Response({
            'user': UserSerializer(user, context=self.get_serializer_context()).data,
            'message': 'User created successfully'
        }, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data['user']

        login(request, user)
        return Response({
            'user': UserSerializer(user).data,
            'message': 'Login successful'
        })


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({'message': 'Logout successful'})


class DashboardView(APIView):
    def get(self, request):
        user = request.user

        # Синхронизация данных
        BankService.sync_user_data(user)

        # Расчет статистики
        accounts = Account.objects.filter(connection__user=user, is_active=True)
        transactions = Transaction.objects.filter(account__connection__user=user)

        total_balance = accounts.aggregate(Sum('balance'))['balance__sum'] or 0

        last_month = datetime.now() - timedelta(days=30)
        recent_transactions = transactions.filter(
            transaction_date__gte=last_month
        )[:10]

        income_transactions = transactions.filter(
            transaction_type='income',
            transaction_date__gte=last_month
        )
        expense_transactions = transactions.filter(
            transaction_type='expense',
            transaction_date__gte=last_month
        )

        total_income = income_transactions.aggregate(Sum('amount'))['amount__sum'] or 0
        total_expenses = expense_transactions.aggregate(Sum('amount'))['amount__sum'] or 0

        data = {
            'total_balance': total_balance,
            'total_income': total_income,
            'total_expenses': total_expenses,
            'connected_accounts_count': accounts.count(),
            'recent_transactions': TransactionSerializer(recent_transactions, many=True).data
        }

        serializer = DashboardSerializer(data)
        return Response(serializer.data)


class BankConnectionListCreateView(generics.ListCreateAPIView):
    serializer_class = BankConnectionSerializer

    def get_queryset(self):
        return BankConnection.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        connection = serializer.save(user=self.request.user)

        # Попытка аутентификации при создании подключения
        try:
            bank_api = BankService.get_bank_api(connection.bank_name)
            auth_data = bank_api.authenticate(connection.login, connection.secret_key)

            connection.access_token = auth_data['access_token']
            connection.refresh_token = auth_data.get('refresh_token', '')
            connection.save()

            # Синхронизация данных после успешной аутентификации
            BankService.sync_user_data(self.request.user)

        except Exception as e:
            connection.delete()
            raise serializers.ValidationError(f"Bank connection failed: {str(e)}")


class AccountListView(generics.ListAPIView):
    serializer_class = AccountSerializer

    def get_queryset(self):
        return Account.objects.filter(connection__user=self.request.user, is_active=True)


class TransactionListView(generics.ListAPIView):
    serializer_class = TransactionSerializer

    def get_queryset(self):
        queryset = Transaction.objects.filter(account__connection__user=self.request.user)

        # Фильтрация по типу транзакции
        transaction_type = self.request.query_params.get('type')
        if transaction_type:
            queryset = queryset.filter(transaction_type=transaction_type)

        # Фильтрация по дате
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')
        if start_date:
            queryset = queryset.filter(transaction_date__gte=start_date)
        if end_date:
            queryset = queryset.filter(transaction_date__lte=end_date)

        return queryset.order_by('-transaction_date')


class ConsentListView(generics.ListAPIView):
    serializer_class = ConsentSerializer

    def get_queryset(self):
        return Consent.objects.filter(user=self.request.user)


@api_view(['POST'])
def sync_data(request):
    """Ручная синхронизация данных"""
    try:
        BankService.sync_user_data(request.user)
        return Response({'message': 'Data synchronized successfully'})
    except Exception as e:
        return Response(
            {'error': f'Sync failed: {str(e)}'},
            status=status.HTTP_400_BAD_REQUEST
        )


class AccountDetailView(generics.RetrieveAPIView):
    serializer_class = AccountSerializer

    def get_queryset(self):
        return Account.objects.filter(connection__user=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)

        # Получение транзакций по счету
        transactions = Transaction.objects.filter(account=instance)

        # Статистика по счету
        last_month = datetime.now() - timedelta(days=30)
        monthly_income = transactions.filter(
            transaction_type='income',
            transaction_date__gte=last_month
        ).aggregate(Sum('amount'))['amount__sum'] or 0

        monthly_expenses = transactions.filter(
            transaction_type='expense',
            transaction_date__gte=last_month
        ).aggregate(Sum('amount'))['amount__sum'] or 0

        response_data = serializer.data
        response_data.update({
            'monthly_income': monthly_income,
            'monthly_expenses': monthly_expenses,
            'recent_transactions': TransactionSerializer(
                transactions.order_by('-transaction_date')[:20],
                many=True
            ).data
        })

        return Response(response_data)
