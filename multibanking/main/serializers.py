# from rest_framework import serializers
# from .models import Account, Transaction, Consent, Bank
#
#
# class BankSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Bank
#         fields = ['id', 'name']
#
#
# class ConsentSerializer(serializers.ModelSerializer):
#     bank_name = serializers.CharField(source='bank.name', read_only=True)
#
#     class Meta:
#         model = Consent
#         fields = ['id', 'bank', 'bank_name', 'status', 'created_at', 'expires_at']
#         read_only_fields = ['status', 'created_at', 'expires_at']
#
#
# class AccountSerializer(serializers.ModelSerializer):
#     bank_name = serializers.CharField(source='consent.bank.name', read_only=True)
#
#     class Meta:
#         model = Account
#         fields = [
#             'id', 'account_id', 'iban', 'currency', 'balance',
#             'available_balance', 'name', 'product', 'bank_name'
#         ]
#
#
# class TransactionSerializer(serializers.ModelSerializer):
#     account_name = serializers.CharField(source='account.name', read_only=True)
#     bank_name = serializers.CharField(source='account.consent.bank.name', read_only=True)
#
#     class Meta:
#         model = Transaction
#         fields = [
#             'id', 'transaction_id', 'amount', 'currency', 'type',
#             'category', 'booking_date', 'value_date', 'creditor_name',
#             'debtor_name', 'description', 'account_name', 'bank_name'
#         ]
#
#
# class FinancialSummarySerializer(serializers.Serializer):
#     total_balance = serializers.DecimalField(max_digits=15, decimal_places=2)
#     total_income = serializers.DecimalField(max_digits=15, decimal_places=2)
#     total_expenses = serializers.DecimalField(max_digits=15, decimal_places=2)
#     connected_accounts = serializers.IntegerField()
# from rest_framework import serializers
# from .models import Account, Transaction, Consent, Bank
#
#
# class BankSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = Bank
#         fields = ['id', 'name']
#
#
# class ConsentSerializer(serializers.ModelSerializer):
#     bank_name = serializers.CharField(source='bank.name', read_only=True)
#
#     class Meta:
#         model = Consent
#         fields = ['id', 'bank', 'bank_name', 'status', 'created_at', 'expires_at']
#         read_only_fields = ['status', 'created_at', 'expires_at']
#
#
# class AccountSerializer(serializers.ModelSerializer):
#     bank_name = serializers.CharField(source='consent.bank.name', read_only=True)
#
#     class Meta:
#         model = Account
#         fields = [
#             'id', 'account_id', 'iban', 'currency', 'balance',
#             'available_balance', 'name', 'product', 'bank_name'
#         ]
#
#
# class TransactionSerializer(serializers.ModelSerializer):
#     account_name = serializers.CharField(source='account.name', read_only=True)
#     bank_name = serializers.CharField(source='account.consent.bank.name', read_only=True)
#
#     class Meta:
#         model = Transaction
#         fields = [
#             'id', 'transaction_id', 'amount', 'currency', 'type',
#             'category', 'booking_date', 'value_date', 'creditor_name',
#             'debtor_name', 'description', 'account_name', 'bank_name'
#         ]
#
#
# class FinancialSummarySerializer(serializers.Serializer):
#     total_balance = serializers.DecimalField(max_digits=15, decimal_places=2)
#     total_income = serializers.DecimalField(max_digits=15, decimal_places=2)
#     total_expenses = serializers.DecimalField(max_digits=15, decimal_places=2)
#     connected_accounts = serializers.IntegerField()

from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import User, BankConnection, Account, Transaction, Consent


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