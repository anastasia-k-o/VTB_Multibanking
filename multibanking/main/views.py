import json
from collections import OrderedDict

from django.contrib.auth import login, logout
from django.db.models import Sum
from django.urls import reverse
from django.utils import timezone
from django.views.generic import TemplateView
from rest_framework import generics, permissions, serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import User, BankConnection, Account, Transaction, Consent, BankProduct, UserProduct, PaymentTemplate, \
    Payment, PocketAlert, PocketTransaction, Pocket
from .serializers import (
    UserSerializer, RegisterSerializer, LoginSerializer,
    BankConnectionSerializer, AccountSerializer, TransactionSerializer,
    ConsentSerializer, DashboardSerializer, UserProductSerializer, BankProductSerializer, PaymentTemplateSerializer,
    PaymentSerializer, PocketAlertSerializer, PocketTransactionSerializer, PocketSerializer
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


def _collect_dashboard_snapshot(user):
    """Возвращает основные данные для формирования дашборда пользователя."""

    BankService.sync_user_data(user)

    accounts = Account.objects.filter(connection__user=user, is_active=True)
    transactions = Transaction.objects.filter(account__connection__user=user)

    total_balance = accounts.aggregate(Sum('balance'))['balance__sum'] or 0

    thirty_days_ago = timezone.now() - timezone.timedelta(days=30)
    recent_transactions = transactions.filter(
        transaction_date__gte=thirty_days_ago
    ).order_by('-transaction_date')[:10]

    income_transactions = transactions.filter(
        transaction_type='income',
        transaction_date__gte=thirty_days_ago
    )
    expense_transactions = transactions.filter(
        transaction_type='expense',
        transaction_date__gte=thirty_days_ago
    )

    total_income = income_transactions.aggregate(Sum('amount'))['amount__sum'] or 0
    total_expenses = expense_transactions.aggregate(Sum('amount'))['amount__sum'] or 0

    pockets = Pocket.objects.filter(user=user, is_active=True)
    alerts = PocketAlert.objects.filter(pocket__user=user).order_by('-created_at')[:6]

    last_sync_candidates = []
    if recent_transactions:
        last_sync_candidates.append(recent_transactions[0].transaction_date)
    latest_connection = BankConnection.objects.filter(user=user).order_by('-created_at').first()
    if latest_connection:
        last_sync_candidates.append(latest_connection.created_at)

    return {
        'total_balance': total_balance,
        'total_income': total_income,
        'total_expenses': total_expenses,
        'connected_accounts_count': accounts.count(),
        'recent_transactions': recent_transactions,
        'pockets': pockets,
        'alerts': alerts,
        'last_sync': max(last_sync_candidates) if last_sync_candidates else timezone.now()
    }


def _format_transactions_for_template(transactions_qs):
    formatted = []
    for tx in transactions_qs:
        formatted.append({
            'description': tx.description,
            'amount': float(tx.amount),
            'currency': tx.currency,
            'transaction_date': timezone.localtime(tx.transaction_date).strftime('%d.%m.%Y %H:%M'),
            'transaction_type': tx.transaction_type,
            'category': tx.category or ''
        })
    return formatted


def _build_chart_points(transactions_qs):
    buckets = OrderedDict()
    ordered_transactions = transactions_qs.order_by('transaction_date')
    for tx in ordered_transactions:
        date_key = timezone.localtime(tx.transaction_date).strftime('%d.%m')
        if date_key not in buckets:
            buckets[date_key] = {'date': date_key, 'income': 0.0, 'expense': 0.0}
        amount = float(tx.amount)
        if tx.transaction_type == 'income':
            buckets[date_key]['income'] += amount
        else:
            buckets[date_key]['expense'] += amount
    return list(buckets.values())


def _summarize_category(queryset, default_label):
    top_entry = queryset.values('category').annotate(total=Sum('amount')).order_by('-total').first()
    if top_entry and top_entry.get('category'):
        return f"Основная категория: {top_entry['category']} — {float(top_entry['total']):,.0f} ₽".replace(',', ' ')
    return default_label


def _format_pockets(pockets_qs):
    formatted = []
    for pocket in pockets_qs:
        limit = float(pocket.budget_limit)
        spent = float(pocket.current_spent)
        progress = 0 if limit == 0 else min(int(round((spent / limit) * 100)), 999)
        if progress >= 100:
            badge = 'danger'
            status_label = 'Лимит превышен'
        elif progress >= 85:
            badge = 'warning'
            status_label = 'Почти достигнут'
        else:
            badge = 'success'
            status_label = 'Все под контролем'

        formatted.append({
            'name': pocket.name,
            'budget_limit': limit,
            'current_spent': spent,
            'currency': pocket.currency,
            'progress': progress,
            'badge': badge,
            'status_label': status_label,
            'categories': pocket.categories or [],
            'next_reset_date': pocket.next_reset_date.strftime('%d.%m.%Y') if pocket.next_reset_date else '—'
        })
    return formatted


def _format_alerts(alerts_qs):
    level_map = {
        'warning': 'warning',
        'limit_reached': 'warning',
        'limit_exceeded': 'danger'
    }
    formatted = []
    for alert in alerts_qs:
        formatted.append({
            'title': f"{alert.pocket.name}",
            'message': alert.message,
            'timestamp': timezone.localtime(alert.created_at).strftime('%d.%m.%Y %H:%M'),
            'level': level_map.get(alert.alert_type, '')
        })
    return formatted


def _sample_dashboard_data():
    now = timezone.now()
    recent_transactions = [
        {
            'description': 'Зарплата',
            'amount': 185000.00,
            'currency': 'RUB',
            'transaction_date': (now - timezone.timedelta(days=2)).strftime('%d.%m.%Y %H:%M'),
            'transaction_type': 'income',
            'category': 'Зарплата'
        },
        {
            'description': 'Оплата аренды',
            'amount': 65000.00,
            'currency': 'RUB',
            'transaction_date': (now - timezone.timedelta(days=1)).strftime('%d.%m.%Y %H:%M'),
            'transaction_type': 'expense',
            'category': 'Жилье'
        },
        {
            'description': 'Покупка техники',
            'amount': 42000.00,
            'currency': 'RUB',
            'transaction_date': now.strftime('%d.%m.%Y %H:%M'),
            'transaction_type': 'expense',
            'category': 'Дом'
        },
        {
            'description': 'Кэшбэк',
            'amount': 3200.00,
            'currency': 'RUB',
            'transaction_date': (now - timezone.timedelta(days=3)).strftime('%d.%m.%Y %H:%M'),
            'transaction_type': 'income',
            'category': 'Кешбэк'
        }
    ]
    chart_points = [
        {'date': (now - timezone.timedelta(days=3)).strftime('%d.%m'), 'income': 180000, 'expense': 35000},
        {'date': (now - timezone.timedelta(days=2)).strftime('%d.%m'), 'income': 5200, 'expense': 12000},
        {'date': (now - timezone.timedelta(days=1)).strftime('%d.%m'), 'income': 0, 'expense': 65000},
        {'date': now.strftime('%d.%m'), 'income': 0, 'expense': 42000},
    ]
    pockets = [
        {
            'name': 'Коммунальные услуги',
            'budget_limit': 15000.0,
            'current_spent': 9800.0,
            'currency': 'RUB',
            'progress': 65,
            'badge': 'success',
            'status_label': 'Все под контролем',
            'categories': ['ЖКХ', 'Связь'],
            'next_reset_date': (now + timezone.timedelta(days=12)).strftime('%d.%m.%Y')
        },
        {
            'name': 'Развлечения',
            'budget_limit': 30000.0,
            'current_spent': 26600.0,
            'currency': 'RUB',
            'progress': 89,
            'badge': 'warning',
            'status_label': 'Почти достигнут',
            'categories': ['Подписки', 'Путешествия'],
            'next_reset_date': (now + timezone.timedelta(days=10)).strftime('%d.%m.%Y')
        },
        {
            'name': 'Питание',
            'budget_limit': 45000.0,
            'current_spent': 45800.0,
            'currency': 'RUB',
            'progress': 102,
            'badge': 'danger',
            'status_label': 'Лимит превышен',
            'categories': ['Продукты', 'Кафе'],
            'next_reset_date': (now + timezone.timedelta(days=5)).strftime('%d.%m.%Y')
        }
    ]
    alerts = [
        {
            'title': 'Карман «Питание»',
            'message': 'Расходы превысили установленный лимит на 800 ₽. Пересмотрите траты или увеличьте лимит.',
            'timestamp': now.strftime('%d.%m.%Y %H:%M'),
            'level': 'danger'
        },
        {
            'title': 'Карман «Развлечения»',
            'message': 'Осталось 11% бюджета. Следующая подписка списывается через 3 дня.',
            'timestamp': (now - timezone.timedelta(hours=5)).strftime('%d.%m.%Y %H:%M'),
            'level': 'warning'
        }
    ]
    total_income = 192200.0
    total_expenses = 110000.0
    total_balance = 248000.0
    net_cash_flow = total_income - total_expenses
    expected_balance = total_balance + net_cash_flow
    suggested_deposit_amount = max(net_cash_flow * 0.35, 0)
    deposit_yield = suggested_deposit_amount * 0.072
    return {
        'total_balance': total_balance,
        'total_income': total_income,
        'total_expenses': total_expenses,
        'connected_accounts_count': 5,
        'recent_transactions': recent_transactions,
        'chart_points': chart_points,
        'pockets': pockets,
        'alerts': alerts,
        'last_sync': now.strftime('%d.%m.%Y %H:%M'),
        'expected_balance': expected_balance,
        'net_cash_flow': net_cash_flow,
        'suggested_deposit_amount': suggested_deposit_amount,
        'deposit_yield': deposit_yield,
        'savings_recommendation': 'Доступно к распределению 36% от чистого денежного потока.',
        'recommendation_summary': 'Положительный денежный поток позволяет усилить подушку безопасности и направить часть средств на вклад.',
        'recurring_payments_hint': 'Запланировано 4 подписки на неделю вперед — 12 400 ₽.',
        'cashflow_trend': 18,
        'income_sources': 'Основная категория: Зарплата — 185 000 ₽',
        'expense_focus': 'Расходы сфокусированы на категориях Жилье и Дом.',
        'suggested_deposit_bank': 'VTB Smart',
        'is_sample_data': True
    }


class DashboardView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        snapshot = _collect_dashboard_snapshot(request.user)
        serializer_payload = {
            'total_balance': snapshot['total_balance'],
            'total_income': snapshot['total_income'],
            'total_expenses': snapshot['total_expenses'],
            'connected_accounts_count': snapshot['connected_accounts_count'],
            'recent_transactions': TransactionSerializer(snapshot['recent_transactions'], many=True).data
        }

        serializer = DashboardSerializer(serializer_payload)
        return Response(serializer.data)

class DashboardPageView(TemplateView):
    template_name = 'main/dashboard.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        if user.is_authenticated:
            snapshot = _collect_dashboard_snapshot(user)
            recent_transactions = _format_transactions_for_template(snapshot['recent_transactions'])
            chart_points = _build_chart_points(snapshot['recent_transactions'])
            pockets = _format_pockets(snapshot['pockets'])
            alerts = _format_alerts(snapshot['alerts'])

            total_income = float(snapshot['total_income'])
            total_expenses = float(snapshot['total_expenses'])
            total_balance = float(snapshot['total_balance'])
            net_cash_flow = total_income - total_expenses
            expected_balance = total_balance + net_cash_flow
            suggested_deposit_amount = max(net_cash_flow * 0.35, 0)
            deposit_yield = suggested_deposit_amount * 0.068

            income_summary = _summarize_category(
                Transaction.objects.filter(account__connection__user=user, transaction_type='income'),
                'Добавьте источники доходов, чтобы увидеть статистику.'
            )
            expense_summary = _summarize_category(
                Transaction.objects.filter(account__connection__user=user, transaction_type='expense'),
                'Планируйте траты по категориям для точного прогноза.'
            )

            first_connection = BankConnection.objects.filter(user=user).first()

            context.update({
                'total_balance': total_balance,
                'total_income': total_income,
                'total_expenses': total_expenses,
                'connected_accounts_count': snapshot['connected_accounts_count'],
                'recent_transactions': recent_transactions,
                'pockets': pockets,
                'alerts': alerts,
                'chart_points': chart_points,
                'last_sync': timezone.localtime(snapshot['last_sync']).strftime('%d.%m.%Y %H:%M'),
                'expected_balance': expected_balance,
                'net_cash_flow': net_cash_flow,
                'suggested_deposit_amount': suggested_deposit_amount,
                'deposit_yield': deposit_yield,
                'savings_recommendation': 'Свободный остаток направлен в рекомендуемый вклад.',
                'recommendation_summary': 'Сервис контролирует бюджеты и предлагает разместить излишки на депозите с лучшей доходностью.',
                'recurring_payments_hint': 'Все регулярные платежи учтены в прогнозе и напомнятся заранее.',
                'cashflow_trend': round(net_cash_flow / total_income * 100, 1) if total_income else 0,
                'income_sources': income_summary,
                'expense_focus': expense_summary,
                'suggested_deposit_bank': first_connection.get_bank_name_display() if first_connection else 'Лучшее предложение банка',
                'is_sample_data': False
            })
        else:
            sample = _sample_dashboard_data()
            context.update(sample)

        chart_points = context.get('chart_points', [])
        context['chart_points_json'] = json.dumps(chart_points, ensure_ascii=False)
        context['chart_meta'] = json.dumps({
            'syncEnabled': user.is_authenticated,
            'syncUrl': reverse('sync-data')
        })
        context.setdefault('recent_transactions', [])
        context.setdefault('pockets', [])
        context.setdefault('alerts', [])
        context['now'] = timezone.now()
        return context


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