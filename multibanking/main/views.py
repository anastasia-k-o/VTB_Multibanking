from rest_framework import generics, status, permissions, serializers
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import login, logout
from django.db.models import Sum, Q
from datetime import datetime, timedelta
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


class DashboardView(APIView):
    def get(self, request):
        user = request.user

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


class PaymentListCreateView(generics.ListCreateAPIView):
    serializer_class = PaymentSerializer

    def get_queryset(self):
        return Payment.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        payment = serializer.save(user=self.request.user)

        # Отправка платежа в банк
        try:
            account = payment.from_account
            connection = account.connection
            bank_api = BankService.get_bank_api(connection.bank_name)

            payment_data = {
                'from_account_number': account.account_number,
                'to_account_number': payment.to_account_number,
                'to_account_name': payment.to_account_name,
                'to_bank_bic': payment.to_bank_bic,
                'amount': float(payment.amount),
                'currency': payment.currency,
                'description': payment.description,
                'payment_type': payment.payment_type
            }

            result = bank_api.create_payment(connection.access_token, payment_data)
            payment.external_payment_id = result.get('paymentId')
            payment.status = 'processing'
            payment.save()

        except Exception as e:
            payment.status = 'failed'
            payment.save()
            raise serializers.ValidationError(f"Payment failed: {str(e)}")


class PaymentTemplateListCreateView(generics.ListCreateAPIView):
    serializer_class = PaymentTemplateSerializer

    def get_queryset(self):
        return PaymentTemplate.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ProductListView(generics.ListAPIView):
    serializer_class = BankProductSerializer

    def get_queryset(self):
        user = self.request.user
        connections = BankConnection.objects.filter(user=user, is_active=True)

        for connection in connections:
            try:
                bank_api = BankService.get_bank_api(connection.bank_name)
                products_data = bank_api.get_products(connection.access_token)

                for product_data in products_data:
                    BankProduct.objects.update_or_create(
                        connection=connection,
                        product_id=product_data['id'],
                        defaults={
                            'name': product_data.get('name', ''),
                            'product_type': product_data.get('type', 'loan'),
                            'description': product_data.get('description', ''),
                            'interest_rate': product_data.get('interestRate'),
                            'min_amount': product_data.get('minAmount'),
                            'max_amount': product_data.get('maxAmount'),
                            'term_min': product_data.get('minTerm'),
                            'term_max': product_data.get('maxTerm'),
                            'features': product_data.get('features', {})
                        }
                    )
            except Exception as e:
                print(f"Error syncing products from {connection.bank_name}: {str(e)}")

        return BankProduct.objects.filter(connection__user=user, is_active=True)


class UserProductListCreateView(generics.ListCreateAPIView):
    serializer_class = UserProductSerializer

    def get_queryset(self):
        return UserProduct.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class PocketListCreateView(generics.ListCreateAPIView):
    serializer_class = PocketSerializer

    def get_queryset(self):
        return Pocket.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        pocket = serializer.save(user=self.request.user)
        PocketService.link_existing_transactions(pocket)


class PocketDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PocketSerializer

    def get_queryset(self):
        return Pocket.objects.filter(user=self.request.user)


class PocketTransactionListView(generics.ListAPIView):
    serializer_class = PocketTransactionSerializer

    def get_queryset(self):
        pocket_id = self.kwargs['pocket_id']
        return PocketTransaction.objects.filter(
            pocket__id=pocket_id,
            pocket__user=self.request.user
        )


class PocketAlertListView(generics.ListAPIView):
    serializer_class = PocketAlertSerializer

    def get_queryset(self):
        return PocketAlert.objects.filter(
            pocket__user=self.request.user,
            is_read=False
        )

    def patch(self, request, *args, **kwargs):
        """Отметить оповещения как прочитанные"""
        alerts = self.get_queryset()
        alerts.update(is_read=True)
        return Response({'message': 'Alerts marked as read'})


class PocketService:
    @staticmethod
    def link_existing_transactions(pocket):
        """Связывание существующих транзакций с карманом"""
        from datetime import datetime, timedelta

        if pocket.periodicity == 'monthly':
            start_date = datetime.now() - timedelta(days=30)
        elif pocket.periodicity == 'quarterly':
            start_date = datetime.now() - timedelta(days=90)
        else:  # yearly
            start_date = datetime.now() - timedelta(days=365)

        transactions = Transaction.objects.filter(
            account__connection__user=pocket.user,
            transaction_date__gte=start_date,
            transaction_type='expense'
        )

        if pocket.categories:
            transactions = transactions.filter(category__in=pocket.categories)

        for transaction in transactions:
            PocketTransaction.objects.get_or_create(
                pocket=pocket,
                transaction=transaction,
                defaults={
                    'amount': transaction.amount,
                    'category': transaction.category,
                    'transaction_date': transaction.transaction_date
                }
            )

        total_spent = PocketTransaction.objects.filter(pocket=pocket).aggregate(Sum('amount'))['amount__sum'] or 0
        pocket.current_spent = total_spent
        pocket.save()
        PocketService.check_pocket_limits(pocket)

    @staticmethod
    def check_pocket_limits(pocket):
        """Проверка лимитов кармана и создание оповещений"""
        spent_percentage = (pocket.current_spent / pocket.budget_limit) * 100

        if spent_percentage >= 100:
            PocketAlert.objects.create(
                pocket=pocket,
                alert_type='limit_exceeded',
                message=f'Лимит кармана "{pocket.name}" превышен на {pocket.current_spent - pocket.budget_limit} RUB'
            )
        elif spent_percentage >= 80:
            PocketAlert.objects.create(
                pocket=pocket,
                alert_type='warning',
                message=f'Лимит кармана "{pocket.name}" почти достигнут ({spent_percentage:.1f}%)'
            )

