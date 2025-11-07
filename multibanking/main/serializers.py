from decimal import Decimal

from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import User, BankConnection, Account, Transaction, Consent, Payment, PaymentTemplate, BankProduct, \
    UserProduct, Pocket, PocketTransaction, PocketAlert


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name')


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True)
    secret_key = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = ('username', 'email', 'password', 'first_name', 'last_name', 'secret_key')

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
            first_name=validated_data.get('first_name', ''),
            last_name=validated_data.get('last_name', ''),
            secret_key=validated_data.get('secret_key', '')
        )
        return user


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField()
    secret_key = serializers.CharField(required=False)

    def validate(self, data):
        username = data.get('username')
        password = data.get('password')

        if username and password:
            user = authenticate(username=username, password=password)
            if user:
                if not user.is_active:
                    raise serializers.ValidationError('User account is disabled.')
                data['user'] = user
            else:
                raise serializers.ValidationError('Unable to log in with provided credentials.')
        else:
            raise serializers.ValidationError('Must include "username" and "password".')

        return data


class BankConnectionSerializer(serializers.ModelSerializer):
    class Meta:
        model = BankConnection
        fields = '__all__'
        read_only_fields = ('user', 'access_token', 'refresh_token')


class AccountSerializer(serializers.ModelSerializer):
    bank_name = serializers.CharField(source='connection.bank_name', read_only=True)

    class Meta:
        model = Account
        fields = '__all__'


class TransactionSerializer(serializers.ModelSerializer):
    account_number = serializers.CharField(source='account.account_number', read_only=True)
    bank_name = serializers.CharField(source='account.connection.bank_name', read_only=True)

    class Meta:
        model = Transaction
        fields = '__all__'

class ConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Consent
        fields = '__all__'
        read_only_fields = ('user',)


class DashboardSerializer(serializers.Serializer):
    total_balance = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_income = serializers.DecimalField(max_digits=15, decimal_places=2)
    total_expenses = serializers.DecimalField(max_digits=15, decimal_places=2)
    connected_accounts_count = serializers.IntegerField()
    recent_transactions = TransactionSerializer(many=True)



class PaymentSerializer(serializers.ModelSerializer):
    from_account_info = serializers.SerializerMethodField()
    bank_name = serializers.CharField(source='from_account.connection.bank_name', read_only=True)

    class Meta:
        model = Payment
        fields = '__all__'
        read_only_fields = ('user', 'external_payment_id', 'status', 'created_at', 'executed_at')

    def get_from_account_info(self, obj):
        return {
            'account_number': obj.from_account.account_number,
            'balance': obj.from_account.balance,
            'currency': obj.from_account.currency
        }


class PaymentTemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTemplate
        fields = '__all__'
        read_only_fields = ('user',)


class CreatePaymentSerializer(serializers.Serializer):
    from_account_id = serializers.IntegerField()
    to_account_number = serializers.CharField(max_length=50)
    to_account_name = serializers.CharField(max_length=255)
    to_bank_bic = serializers.CharField(max_length=11, required=False, allow_blank=True)
    amount = serializers.DecimalField(max_digits=15, decimal_places=2, min_value=Decimal('0.01'))
    currency = serializers.CharField(max_length=3, default='RUB')
    payment_type = serializers.ChoiceField(choices=Payment.PAYMENT_TYPES)
    description = serializers.CharField(required=False, allow_blank=True)


class BankProductSerializer(serializers.ModelSerializer):
    bank_name = serializers.CharField(source='connection.bank_name', read_only=True)

    class Meta:
        model = BankProduct
        fields = '__all__'


class UserProductSerializer(serializers.ModelSerializer):
    product_details = BankProductSerializer(source='product', read_only=True)
    account_number = serializers.CharField(source='account.account_number', read_only=True)

    class Meta:
        model = UserProduct
        fields = '__all__'
        read_only_fields = ('user',)


class PocketSerializer(serializers.ModelSerializer):
    spent_percentage = serializers.SerializerMethodField()
    days_until_reset = serializers.SerializerMethodField()

    class Meta:
        model = Pocket
        fields = '__all__'
        read_only_fields = ('user', 'current_spent', 'next_reset_date', 'created_at')

    def get_spent_percentage(self, obj):
        if obj.budget_limit > 0:
            return round((obj.current_spent / obj.budget_limit) * 100, 2)
        return 0

    def get_days_until_reset(self, obj):
        from datetime import date
        delta = obj.next_reset_date - date.today()
        return delta.days


class CreatePocketSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=255)
    pocket_type = serializers.ChoiceField(choices=Pocket.POCKET_TYPES)
    budget_limit = serializers.DecimalField(max_digits=15, decimal_places=2, min_value=Decimal('0.01'))
    currency = serializers.CharField(max_length=3, default='RUB')
    categories = serializers.ListField(
        child=serializers.CharField(max_length=100)
    )
    periodicity = serializers.ChoiceField(choices=Pocket.PERIODICITY)


class PocketTransactionSerializer(serializers.ModelSerializer):
    transaction_details = TransactionSerializer(source='transaction', read_only=True)

    class Meta:
        model = PocketTransaction
        fields = '__all__'


class PocketAlertSerializer(serializers.ModelSerializer):
    pocket_name = serializers.CharField(source='pocket.name', read_only=True)

    class Meta:
        model = PocketAlert
        fields = '__all__'