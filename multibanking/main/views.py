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


# from rest_framework import viewsets, status
# from rest_framework.decorators import api_view, action
# from rest_framework.response import Response
# from django.contrib.auth.decorators import login_required
# from django.shortcuts import render
# from django.utils import timezone
# from datetime import timedelta
# import json
#
# from .models import Bank, Consent, Account, Transaction
# from .services import BankAPIService, AnalyticsService
# from .serializers import (
#     AccountSerializer, TransactionSerializer,
#     ConsentSerializer, BankSerializer
# )
#
#
# # HTML страницы
# @login_required
# def home(request):
#     """Главная страница"""
#     return render(request, 'main/home.html')
#
#
# @login_required
# def accounts_page(request):
#     """Страница счетов"""
#     return render(request, 'main/accounts.html')
#
#
# @login_required
# def transactions_page(request):
#     """Страница транзакций"""
#     return render(request, 'main/transactions.html')
#
#
# @login_required
# def consents_page(request):
#     """Страница согласий"""
#     return render(request, 'main/consents.html')
#
#
# # API ViewSets
# class AccountViewSet(viewsets.ReadOnlyModelViewSet):
#     serializer_class = AccountSerializer
#
#     def get_queryset(self):
#         return Account.objects.filter(consent__user=self.request.user)
#
#     @action(detail=True, methods=['get'])
#     def transactions(self, request, pk=None):
#         """Транзакции конкретного счета"""
#         account = self.get_object()
#         transactions = Transaction.objects.filter(account=account)
#         serializer = TransactionSerializer(transactions, many=True)
#         return Response(serializer.data)
#
#     @action(detail=True, methods=['get'])
#     def analytics(self, request, pk=None):
#         """Аналитика по счету"""
#         account = self.get_object()
#         transactions = Transaction.objects.filter(account=account)
#
#         categories = AnalyticsService.categorize_transactions(transactions)
#         monthly_trends = AnalyticsService.get_monthly_trends(transactions)
#
#         return Response({
#             'categories': categories,
#             'monthly_trends': monthly_trends,
#             'total_income': sum(float(t.amount) for t in transactions if t.type == 'credit'),
#             'total_expenses': sum(float(t.amount) for t in transactions if t.type == 'debit'),
#         })
#
#
# class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
#     serializer_class = TransactionSerializer
#
#     def get_queryset(self):
#         return Transaction.objects.filter(account__consent__user=self.request.user)
#
#
# class ConsentViewSet(viewsets.ModelViewSet):
#     serializer_class = ConsentSerializer
#
#     def get_queryset(self):
#         return Consent.objects.filter(user=self.request.user)
#
#     def create(self, request):
#         """Создание нового согласия"""
#         bank_id = request.data.get('bank_id')
#         try:
#             bank = Bank.objects.get(id=bank_id)
#
#             # Для демо создаем фиктивное согласие
#             consent = Consent.objects.create(
#                 user=request.user,
#                 bank=bank,
#                 consent_id=f"consent_{bank.name}_{request.user.id}_{timezone.now().timestamp()}",
#                 status='active',
#                 expires_at=timezone.now() + timedelta(days=90)
#             )
#
#             serializer = self.get_serializer(consent)
#             return Response(serializer.data, status=status.HTTP_201_CREATED)
#         except Bank.DoesNotExist:
#             return Response(
#                 {'error': 'Банк не найден'},
#                 status=status.HTTP_404_NOT_FOUND
#             )
#
#
# @api_view(['GET'])
# @login_required
# def financial_summary(request):
#     """Общая финансовая сводка для главной страницы"""
#     try:
#         accounts = Account.objects.filter(consent__user=request.user)
#         transactions = Transaction.objects.filter(account__consent__user=request.user)
#
#         summary = AnalyticsService.calculate_financial_summary(accounts, transactions)
#         recent_transactions = TransactionSerializer(
#             transactions.order_by('-booking_date')[:10],
#             many=True
#         ).data
#
#         chart_data = {
#             'categories': AnalyticsService.categorize_transactions(transactions),
#             'monthly_trends': AnalyticsService.get_monthly_trends(transactions),
#         }
#
#         return Response({
#             'summary': summary,
#             'recent_transactions': recent_transactions,
#             'chart_data': chart_data
#         })
#     except Exception as e:
#         return Response(
#             {'error': str(e)},
#             status=status.HTTP_500_INTERNAL_SERVER_ERROR
#         )
# from rest_framework import viewsets, status
# from rest_framework.decorators import api_view, action
# from rest_framework.response import Response
# from django.contrib.auth.decorators import login_required
# from django.shortcuts import render
# from .models import Bank, Consent, Account, Transaction
# from .services import BankAPIService, AnalyticsService
# from .serializers import (
#     AccountSerializer, TransactionSerializer,
#     ConsentSerializer, FinancialSummarySerializer
# )
#
#
# @login_required
# def home(request):
#     """Главная страница"""
#     return render(request, 'main/home.html')
#
#
# @login_required
# def accounts_page(request):
#     """Страница счетов"""
#     return render(request, 'main/accounts.html')
#
#
# @login_required
# def transactions_page(request):
#     """Страница транзакций"""
#     return render(request, 'main/transactions.html')
#
#
# @login_required
# def consents_page(request):
#     """Страница согласий"""
#     return render(request, 'main/consents.html')
#
#
# class AccountViewSet(viewsets.ModelViewSet):
#     serializer_class = AccountSerializer
#
#     def get_queryset(self):
#         return Account.objects.filter(consent__user=self.request.user)
#
#     @action(detail=True, methods=['get'])
#     def transactions(self, request, pk=None):
#         """Транзакции конкретного счета"""
#         account = self.get_object()
#         transactions = Transaction.objects.filter(account=account)
#         serializer = TransactionSerializer(transactions, many=True)
#         return Response(serializer.data)
#
#     @action(detail=True, methods=['get'])
#     def analytics(self, request, pk=None):
#         """Аналитика по счету"""
#         account = self.get_object()
#         transactions = Transaction.objects.filter(account=account)
#
#         categories = AnalyticsService.categorize_transactions(transactions)
#         monthly_trends = AnalyticsService.get_monthly_trends(transactions)
#
#         return Response({
#             'categories': categories,
#             'monthly_trends': monthly_trends,
#             'total_income': sum(t.amount for t in transactions if t.type == 'credit'),
#             'total_expenses': sum(t.amount for t in transactions if t.type == 'debit'),
#         })
#
#
# class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
#     serializer_class = TransactionSerializer
#
#     def get_queryset(self):
#         return Transaction.objects.filter(account__consent__user=self.request.user)
#
#
# class ConsentViewSet(viewsets.ModelViewSet):
#     serializer_class = ConsentSerializer
#
#     def get_queryset(self):
#         return Consent.objects.filter(user=self.request.user)
#
#     def create(self, request):
#         """Создание нового согласия"""
#         bank_id = request.data.get('bank_id')
#         bank = Bank.objects.get(id=bank_id)
#
#         # Здесь должна быть логика инициации процесса согласия с банком
#         # Для демо создаем фиктивное согласие
#         consent = Consent.objects.create(
#             user=request.user,
#             bank=bank,
#             consent_id=f"consent_{bank.name}_{request.user.id}",
#             status='active',
#             expires_at=datetime.now() + timedelta(days=90)
#         )
#
#         serializer = self.get_serializer(consent)
#         return Response(serializer.data, status=status.HTTP_201_CREATED)
#
#
# @api_view(['GET'])
# def financial_summary(request):
#     """Общая финансовая сводка для главной страницы"""
#     accounts = Account.objects.filter(consent__user=request.user)
#     transactions = Transaction.objects.filter(account__consent__user=request.user)
#
#     summary = AnalyticsService.calculate_financial_summary(accounts, transactions)
#     recent_transactions = TransactionSerializer(
#         transactions.order_by('-booking_date')[:10],
#         many=True
#     ).data
#
#     chart_data = {
#         'categories': AnalyticsService.categorize_transactions(transactions),
#         'monthly_trends': AnalyticsService.get_monthly_trends(transactions),
#     }
#
#     return Response({
#         'summary': summary,
#         'recent_transactions': recent_transactions,
#         'chart_data': chart_data
#     })
#
#
#
#
#
#
# # # from django.shortcuts import render, redirect
# # # from django.views.decorators.csrf import csrf_exempt
# # # from .services import BankAggregator
# # #
# # # # Простые credentials для входа (можно хранить в settings.py)
# # # ALLOWED_USERS = {
# # #     'admin': 'password123',
# # #     'user': 'user123',
# # # }
# # #
# # # def simple_login(request):
# # #     """Простая аутентификация без БД"""
# # #     if request.method == 'POST':
# # #         username = request.POST.get('username')
# # #         password = request.POST.get('password')
# # #         team_client_id = request.POST.get('team_client_id')
# # #         team_client_secret = request.POST.get('team_client_secret')
# # #
# # #         # Проверяем credentials
# # #         if username in ALLOWED_USERS and ALLOWED_USERS[username] == password:
# # #             # Сохраняем в сессии
# # #             request.session['user_authenticated'] = True
# # #             request.session['username'] = username
# # #             if team_client_id and team_client_secret:
# # #                 request.session['team_credentials'] = {
# # #                     'client_id': team_client_id,
# # #                     'client_secret': team_client_secret
# # #                 }
# # #             request.session.modified = True
# # #             return redirect('dashboard')
# # #         else:
# # #             return render(request, 'main/login.html', {'error': 'Неверный логин или пароль'})
# # #
# # #     return render(request, 'main/login.html')
# # #
# # # def simple_logout(request):
# # #     """Выход без БД"""
# # #     request.session.flush()
# # #     return redirect('login')
# # #
# # # def login_required(view_func):
# # #     """Декоратор для проверки аутентификации без БД"""
# # #     def wrapper(request, *args, **kwargs):
# # #         if not request.session.get('user_authenticated'):
# # #             return redirect('login')
# # #         return view_func(request, *args, **kwargs)
# # #     return wrapper
# # #
# # # @login_required
# # # def dashboard(request):
# # #     """Главная страница"""
# # #     team_credentials = request.session.get('team_credentials', {})
# # #     user_bank_credentials = request.session.get('bank_credentials', {})
# # #
# # #     if not team_credentials or not user_bank_credentials:
# # #         return render(request, 'main/setup_credentials.html', {
# # #             'setup_required': True,
# # #             'team_credentials_missing': not team_credentials,
# # #             'bank_credentials_missing': not user_bank_credentials
# # #         })
# # #
# # #     # Создаем агрегатор с TEAM credentials
# # #     aggregator = BankAggregator(
# # #         team_client_id=team_credentials['client_id'],
# # #         team_client_secret=team_credentials['client_secret']
# # #     )
# # #
# # #     # Получаем данные в реальном времени
# # #     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
# # #
# # #     context = {
# # #         'sum_balance': f"{financial_data['sum_balance']:,.2f}",
# # #         'count_accounts': financial_data['count_accounts'],
# # #         'connected_banks': financial_data['connected_banks'],
# # #         'accounts': financial_data['accounts'],
# # #         'errors': financial_data.get('errors', []),
# # #         'has_data': financial_data['connected_banks'] > 0,
# # #         'setup_required': False
# # #     }
# # #
# # #     return render(request, 'main/dashboard.html', context)
# # #
# # # @login_required
# # # def setup_credentials(request):
# # #     """Настройка credentials для банков"""
# # #     if request.method == 'POST':
# # #         # Сохраняем BANK credentials
# # #         credentials = {}
# # #
# # #         banks = ['VBank', 'ABank', 'SBank']
# # #         for bank in banks:
# # #             username = request.POST.get(f'{bank.lower()}_username')
# # #             password = request.POST.get(f'{bank.lower()}_password')
# # #
# # #             if username and password:
# # #                 credentials[bank] = {
# # #                     'username': username,
# # #                     'password': password,
# # #                 }
# # #
# # #         request.session['bank_credentials'] = credentials
# # #         request.session.modified = True
# # #
# # #         print(f"✅ Сохранены BANK credentials для {len(credentials)} банков")
# # #         return redirect('dashboard')
# # #
# # #     return render(request, 'main/setup_credentials.html')
# # #
# # # @login_required
# # # def clear_credentials(request):
# # #     """Очистка credentials из сессии"""
# # #     if 'bank_credentials' in request.session:
# # #         del request.session['bank_credentials']
# # #     if 'team_credentials' in request.session:
# # #         del request.session['team_credentials']
# # #     print("🗑️ Все credentials очищены")
# # #     return redirect('dashboard')
# # # from django.http import JsonResponse
# # # from django.shortcuts import render, redirect
# # # from django.views.decorators.csrf import csrf_exempt
# # # from .services import BankAggregator
# # #
# # # # Простые credentials для входа
# # # ALLOWED_USERS = {
# # #     'admin': 'password123',
# # #     'user': 'user123',
# # # }
# # #
# # #
# # # def simple_login(request):
# # #     """Простая аутентификация без БД"""
# # #     if request.method == 'POST':
# # #         username = request.POST.get('username')
# # #         password = request.POST.get('password')
# # #         team_client_id = request.POST.get('team_client_id')
# # #         team_client_secret = request.POST.get('team_client_secret')
# # #
# # #         print(f"🔐 Попытка входа: {username}")
# # #         print(f"📋 Team ID: {team_client_id}")
# # #
# # #         # Проверяем credentials
# # #         if username in ALLOWED_USERS and ALLOWED_USERS[username] == password:
# # #             # Сохраняем в сессии
# # #             request.session['user_authenticated'] = True
# # #             request.session['username'] = username
# # #             if team_client_id and team_client_secret:
# # #                 request.session['team_credentials'] = {
# # #                     'client_id': team_client_id,
# # #                     'client_secret': team_client_secret
# # #                 }
# # #             request.session.modified = True
# # #             print(f"✅ Успешный вход для пользователя: {username}")
# # #             return redirect('dashboard')
# # #         else:
# # #             print(f"❌ Неверные credentials для: {username}")
# # #             return render(request, 'main/login.html', {'error': 'Неверный логин или пароль'})
# # #
# # #     return render(request, 'main/login.html')
# # #
# # #
# # # def simple_logout(request):
# # #     """Выход без БД"""
# # #     request.session.flush()
# # #     print("🚪 Пользователь вышел из системы")
# # #     return redirect('login')
# # #
# # #
# # # def login_required(view_func):
# # #     """Декоратор для проверки аутентификации без БД"""
# # #
# # #     def wrapper(request, *args, **kwargs):
# # #         if not request.session.get('user_authenticated'):
# # #             return redirect('login')
# # #         return view_func(request, *args, **kwargs)
# # #
# # #     return wrapper
# # #
# # #
# # # @login_required
# # # def dashboard(request):
# # #     """Главная страница"""
# # #     team_credentials = request.session.get('team_credentials', {})
# # #     user_bank_credentials = request.session.get('bank_credentials', {})
# # #
# # #     print(
# # #         f"📊 Dashboard: user={request.session.get('username')}, team_creds={bool(team_credentials)}, bank_creds={bool(user_bank_credentials)}")
# # #
# # #     if not team_credentials:
# # #         return render(request, 'main/setup_credentials.html', {
# # #             'setup_required': True,
# # #             'team_credentials_missing': True,
# # #             'bank_credentials_missing': not user_bank_credentials
# # #         })
# # #
# # #     if not user_bank_credentials:
# # #         return render(request, 'main/setup_credentials.html', {
# # #             'setup_required': True,
# # #             'team_credentials_missing': False,
# # #             'bank_credentials_missing': True
# # #         })
# # #
# # #     # Создаем агрегатор с TEAM credentials
# # #     aggregator = BankAggregator(
# # #         team_client_id=team_credentials['client_id'],
# # #         team_client_secret=team_credentials['client_secret']
# # #     )
# # #
# # #     # Получаем данные в реальном времени
# # #     print("🔄 Запрашиваем данные из банков...")
# # #     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
# # #
# # #     context = {
# # #         'sum_balance': f"{financial_data['sum_balance']:,.2f}",
# # #         'count_accounts': financial_data['count_accounts'],
# # #         'connected_banks': financial_data['connected_banks'],
# # #         'accounts': financial_data['accounts'],
# # #         'errors': financial_data.get('errors', []),
# # #         'has_data': financial_data['connected_banks'] > 0,
# # #         'setup_required': False
# # #     }
# # #
# # #     print(f"✅ Данные получены: {financial_data['connected_banks']} банков, {financial_data['count_accounts']} счетов")
# # #     return render(request, 'main/dashboard.html', context)
# # #
# # #
# # # @login_required
# # # def setup_credentials(request):
# # #     """Настройка credentials для банков"""
# # #     if request.method == 'POST':
# # #         # Сохраняем BANK credentials
# # #         credentials = {}
# # #
# # #         banks = ['VBank', 'ABank', 'SBank']
# # #         for bank in banks:
# # #             username = request.POST.get(f'{bank.lower()}_username')
# # #             password = request.POST.get(f'{bank.lower()}_password')
# # #
# # #             if username and password:
# # #                 credentials[bank] = {
# # #                     'username': username,
# # #                     'password': password,
# # #                 }
# # #                 print(f"✅ Добавлены credentials для {bank}: {username}")
# # #
# # #         request.session['bank_credentials'] = credentials
# # #         request.session.modified = True
# # #
# # #         print(f"💾 Сохранены BANK credentials для {len(credentials)} банков")
# # #         return redirect('dashboard')
# # #
# # #     return render(request, 'main/setup_credentials.html')
# # #
# # #
# # # @login_required
# # # def clear_credentials(request):
# # #     """Очистка credentials из сессии"""
# # #     if 'bank_credentials' in request.session:
# # #         del request.session['bank_credentials']
# # #         print("🗑️ BANK credentials очищены")
# # #     if 'team_credentials' in request.session:
# # #         del request.session['team_credentials']
# # #         print("🗑️ TEAM credentials очищены")
# # #     return redirect('dashboard')
# # #
# # #
# # # @login_required
# # # def api_financial_data(request):
# # #     """API endpoint для фронтенда"""
# # #     team_credentials = request.session.get('team_credentials', {})
# # #     user_bank_credentials = request.session.get('bank_credentials', {})
# # #
# # #     if not team_credentials or not user_bank_credentials:
# # #         return JsonResponse({'error': 'Credentials not set'}, status=400)
# # #
# # #     aggregator = BankAggregator(
# # #         team_client_id=team_credentials['client_id'],
# # #         team_client_secret=team_credentials['client_secret']
# # #     )
# # #
# # #     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
# # #     return JsonResponse(financial_data)
# # from django.shortcuts import render, redirect
# # from django.http import JsonResponse
# # from .services import BankAggregator
# #
# #
# # def simple_login(request):
# #     """Аутентификация через проверку банковских credentials"""
# #     if request.method == 'POST':
# #         team_client_id = request.POST.get('team_client_id')
# #         team_client_secret = request.POST.get('team_client_secret')
# #
# #         # Дополнительные банковские credentials для проверки
# #         vbank_username = request.POST.get('vbank_username')
# #         vbank_password = request.POST.get('vbank_password')
# #
# #         print(f"🔐 Попытка аутентификации через банковские API")
# #         print(f"📋 Team ID: {team_client_id}")
# #
# #         # Проверяем, что есть минимальные credentials
# #         if not team_client_id or not team_client_secret:
# #             return render(request, 'main/login.html', {
# #                 'error': 'Необходимо указать Team Client ID и Secret'
# #             })
# #
# #         # Пробуем проверить credentials через BankAggregator
# #         try:
# #             # Создаем временный агрегатор для проверки
# #             aggregator = BankAggregator(
# #                 team_client_id=team_client_id,
# #                 team_client_secret=team_client_secret
# #             )
# #
# #             # Пробуем получить банковский токен (базовая проверка)
# #             test_token = aggregator._get_bank_token_live('VBank')
# #
# #             if test_token:
# #                 # Сохраняем в сессии
# #                 request.session['user_authenticated'] = True
# #                 request.session['team_credentials'] = {
# #                     'client_id': team_client_id,
# #                     'client_secret': team_client_secret
# #                 }
# #
# #                 # Если есть банковские credentials, сохраняем их
# #                 if vbank_username and vbank_password:
# #                     request.session['bank_credentials'] = {
# #                         'VBank': {
# #                             'username': vbank_username,
# #                             'password': vbank_password,
# #                             'client_id': f"{team_client_id}-{vbank_username}"
# #                         }
# #                     }
# #
# #                 request.session.modified = True
# #                 print(f"✅ Успешная аутентификация через банковские API")
# #                 return redirect('dashboard')
# #             else:
# #                 return render(request, 'main/login.html', {
# #                     'error': 'Неверные Team credentials или проблема с банковским API'
# #                 })
# #
# #         except Exception as e:
# #             print(f"❌ Ошибка аутентификации: {e}")
# #             return render(request, 'main/login.html', {
# #                 'error': f'Ошибка подключения к банковским API: {str(e)}'
# #             })
# #
# #     return render(request, 'main/login.html')
# #
# #
# # def simple_logout(request):
# #     """Выход из системы"""
# #     request.session.flush()
# #     print("🚪 Пользователь вышел из системы")
# #     return redirect('login')
# #
# #
# # def login_required(view_func):
# #     """Декоратор для проверки аутентификации"""
# #
# #     def wrapper(request, *args, **kwargs):
# #         if not request.session.get('user_authenticated'):
# #             return redirect('login')
# #         return view_func(request, *args, **kwargs)
# #
# #     return wrapper
# #
# #
# # @login_required
# # def dashboard(request):
# #     """Главная страница - агрегированные данные из всех банков"""
# #     team_credentials = request.session.get('team_credentials', {})
# #     user_bank_credentials = request.session.get('bank_credentials', {})
# #
# #     print(f"📊 Dashboard: team_creds={bool(team_credentials)}, bank_creds={bool(user_bank_credentials)}")
# #
# #     if not team_credentials:
# #         return render(request, 'main/setup_credentials.html', {
# #             'setup_required': True,
# #             'team_credentials_missing': True,
# #             'bank_credentials_missing': not user_bank_credentials
# #         })
# #
# #     if not user_bank_credentials:
# #         return render(request, 'main/setup_credentials.html', {
# #             'setup_required': True,
# #             'team_credentials_missing': False,
# #             'bank_credentials_missing': True
# #         })
# #
# #     # Создаем агрегатор с TEAM credentials
# #     aggregator = BankAggregator(
# #         team_client_id=team_credentials['client_id'],
# #         team_client_secret=team_credentials['client_secret']
# #     )
# #
# #     # Получаем данные из банков в реальном времени
# #     print("🔄 Запрашиваем данные из банков через API...")
# #     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
# #
# #     context = {
# #         'sum_balance': f"{financial_data['sum_balance']:,.2f}",
# #         'count_accounts': financial_data['count_accounts'],
# #         'connected_banks': financial_data['connected_banks'],
# #         'accounts': financial_data['accounts'],
# #         'errors': financial_data.get('errors', []),
# #         'has_data': financial_data['connected_banks'] > 0,
# #         'setup_required': False
# #     }
# #
# #     print(f"✅ Данные получены: {financial_data['connected_banks']} банков, {financial_data['count_accounts']} счетов")
# #     return render(request, 'main/dashboard.html', context)
# #
# #
# # @login_required
# # def setup_credentials(request):
# #     """Настройка credentials для доступа к банковским API"""
# #     if request.method == 'POST':
# #         # Сохраняем BANK credentials (логины/пароли для каждого банка)
# #         credentials = {}
# #
# #         banks = ['VBank', 'ABank', 'SBank']
# #         for bank in banks:
# #             username = request.POST.get(f'{bank.lower()}_username')
# #             password = request.POST.get(f'{bank.lower()}_password')
# #
# #             if username and password:
# #                 team_client_id = request.session.get('team_credentials', {}).get('client_id', 'team')
# #                 credentials[bank] = {
# #                     'username': username,
# #                     'password': password,
# #                     'client_id': f"{team_client_id}-{username}"
# #                 }
# #                 print(f"✅ Добавлены credentials для {bank}: {username}")
# #
# #         request.session['bank_credentials'] = credentials
# #         request.session.modified = True
# #
# #         print(f"💾 Сохранены BANK credentials для {len(credentials)} банков")
# #         return redirect('dashboard')
# #
# #     return render(request, 'main/setup_credentials.html')
# #
# #
# # @login_required
# # def clear_credentials(request):
# #     """Очистка всех credentials из сессии"""
# #     if 'bank_credentials' in request.session:
# #         del request.session['bank_credentials']
# #         print("🗑️ BANK credentials очищены")
# #     if 'team_credentials' in request.session:
# #         del request.session['team_credentials']
# #         print("🗑️ TEAM credentials очищены")
# #     request.session['user_authenticated'] = False
# #     return redirect('login')
# #
# #
# # @login_required
# # def api_financial_data(request):
# #     """API endpoint для фронтенда (JSON данные)"""
# #     team_credentials = request.session.get('team_credentials', {})
# #     user_bank_credentials = request.session.get('bank_credentials', {})
# #
# #     if not team_credentials or not user_bank_credentials:
# #         return JsonResponse({'error': 'Credentials not set'}, status=400)
# #
# #     aggregator = BankAggregator(
# #         team_client_id=team_credentials['client_id'],
# #         team_client_secret=team_credentials['client_secret']
# #     )
# #
# #     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
# #     return JsonResponse(financial_data)
from django.shortcuts import render
from django.contrib.auth.decorators import login_required

@login_required
def home(request):
    """Главная страница"""
    return render(request, 'main/home.html')

@login_required
def accounts_page(request):
    """Страница счетов"""
    return render(request, 'main/accounts.html')

@login_required
def transactions_page(request):
    """Страница транзакций"""
    return render(request, 'main/transactions.html')

@login_required
def consents_page(request):
    """Страница согласий"""
    return render(request, 'main/consents.html')