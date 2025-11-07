# import requests
# import json
# from django.conf import settings
# from datetime import datetime, timedelta
#
#
# class BankAPIService:
#     def __init__(self, bank_name):
#         self.bank_config = settings.BANK_APIS.get(bank_name)
#         if self.bank_config:
#             self.base_url = self.bank_config['base_url']
#             self.auth_url = self.bank_config['auth_url']
#         else:
#             raise Exception(f"Конфигурация для банка {bank_name} не найдена")
#
#     def get_access_token(self, client_id, client_secret):
#         """Получение access token для API банка"""
#         # Для демо возвращаем фиктивный токен
#         return f"demo_token_{client_id}"
#
#     def get_accounts(self, access_token, consent_id):
#         """Получение списка счетов"""
#         # Для демо возвращаем фиктивные данные
#         return [
#             {
#                 'accountId': f'acc_123_{consent_id}',
#                 'iban': 'RU02123456789012345678',
#                 'currency': 'RUB',
#                 'balance': {'amount': '150000.00'},
#                 'availableBalance': {'amount': '160000.00'},
#                 'name': 'Основной счет',
#                 'product': 'Демо продукт'
#             }
#         ]
#
#     def get_transactions(self, access_token, consent_id, account_id, date_from=None):
#         """Получение транзакций по счету"""
#         # Для демо возвращаем фиктивные транзакции
#         return [
#             {
#                 'transactionId': f'tx_1_{account_id}',
#                 'transactionAmount': {'amount': '-1500.00', 'currency': 'RUB'},
#                 'bookingDate': '2024-01-15',
#                 'creditorName': 'Магазин Продукты',
#                 'remittanceInformationUnstructured': 'Покупка в магазине'
#             },
#             {
#                 'transactionId': f'tx_2_{account_id}',
#                 'transactionAmount': {'amount': '50000.00', 'currency': 'RUB'},
#                 'bookingDate': '2024-01-10',
#                 'debtorName': 'Работодатель',
#                 'remittanceInformationUnstructured': 'Зарплата'
#             }
#         ]
#
#
# class AnalyticsService:
#     @staticmethod
#     def calculate_financial_summary(accounts, transactions):
#         """Расчет общей финансовой сводки"""
#         total_balance = sum(float(account.balance) for account in accounts)
#         total_income = sum(float(t.amount) for t in transactions if t.type == 'credit')
#         total_expenses = sum(float(t.amount) for t in transactions if t.type == 'debit')
#         connected_accounts = accounts.count()
#
#         return {
#             'total_balance': total_balance,
#             'total_income': total_income,
#             'total_expenses': total_expenses,
#             'connected_accounts': connected_accounts
#         }
#
#     @staticmethod
#     def categorize_transactions(transactions):
#         """Категоризация транзакций для графиков"""
#         categories = {}
#         for transaction in transactions:
#             category = transaction.category
#             if category not in categories:
#                 categories[category] = 0
#             categories[category] += float(transaction.amount)
#
#         return categories
#
#     @staticmethod
#     def get_monthly_trends(transactions):
#         """Анализ месячных трендов"""
#         monthly_data = {}
#         for transaction in transactions:
#             month_key = transaction.booking_date.strftime('%Y-%m')
#             if month_key not in monthly_data:
#                 monthly_data[month_key] = {'income': 0, 'expenses': 0}
#
#             if transaction.type == 'credit':
#                 monthly_data[month_key]['income'] += float(transaction.amount)
#             else:
#                 monthly_data[month_key]['expenses'] += float(transaction.amount)
#
#         return monthly_data

import requests
import json
from datetime import datetime, timedelta
from django.conf import settings

import requests
import json
from datetime import datetime, timedelta
from django.conf import settings

from multibanking.main.models import Transaction, Account, BankConnection

"TODO прописать методы для base bank api"

class BaseBankAPI:
    def __init__(self, bank_name, base_url):
        self.bank_name = bank_name
        self.base_url = base_url

    def authenticate(self, login, secret_key):
        """Аутентификация в банке"""
        raise NotImplementedError

    def get_accounts(self, access_token):
        """Получение списка счетов"""
        raise NotImplementedError

    def get_transactions(self, access_token, account_id, from_date=None, to_date=None):
        """Получение транзакций по счету"""
        raise NotImplementedError

    def create_consent(self, access_token, permissions):
        """Создание согласия на доступ к данным"""
        raise NotImplementedError

    def get_consents(self, access_token):
        """Получение списка согласий"""
        raise NotImplementedError


class VBankAPI(BaseBankAPI):
    def __init__(self):
        super().__init__('vbank', 'https://api.vbank.open.bankingapi.ru')

    def authenticate(self, login, secret_key):
        url = f"{self.base_url}/oauth/token"
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        data = {
            'grant_type': 'client_credentials',
            'client_id': login,
            'client_secret': secret_key,
            'scope': 'accounts transactions'
        }

        try:
            response = requests.post(url, headers=headers, data=data, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"VBank authentication failed: {str(e)}")

    def get_accounts(self, access_token):
        url = f"{self.base_url}/v1/accounts"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.json().get('accounts', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get accounts from VBank: {str(e)}")

    def get_transactions(self, access_token, account_id, from_date=None, to_date=None):
        url = f"{self.base_url}/v1/accounts/{account_id}/transactions"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        params = {}
        if from_date:
            params['fromDate'] = from_date
        if to_date:
            params['toDate'] = to_date

        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            return response.json().get('transactions', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get transactions from VBank: {str(e)}")


class ABankAPI(BaseBankAPI):
    def __init__(self):
        super().__init__('abank', 'https://api.abank.open.bankingapi.ru')

    def authenticate(self, login, secret_key):
        url = f"{self.base_url}/oauth/token"
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        data = {
            'grant_type': 'client_credentials',
            'client_id': login,
            'client_secret': secret_key,
            'scope': 'accounts transactions'
        }

        try:
            response = requests.post(url, headers=headers, data=data, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"ABank authentication failed: {str(e)}")

    def get_accounts(self, access_token):
        url = f"{self.base_url}/v1/accounts"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.json().get('accounts', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get accounts from ABank: {str(e)}")

    def get_transactions(self, access_token, account_id, from_date=None, to_date=None):
        url = f"{self.base_url}/v1/accounts/{account_id}/transactions"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        params = {}
        if from_date:
            params['fromDate'] = from_date
        if to_date:
            params['toDate'] = to_date

        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            return response.json().get('transactions', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get transactions from ABank: {str(e)}")


class SBankAPI(BaseBankAPI):
    def __init__(self):
        super().__init__('sbank', 'https://api.sbank.open.bankingapi.ru')

    def authenticate(self, login, secret_key):
        url = f"{self.base_url}/oauth/token"
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded'
        }
        data = {
            'grant_type': 'client_credentials',
            'client_id': login,
            'client_secret': secret_key,
            'scope': 'accounts transactions'
        }

        try:
            response = requests.post(url, headers=headers, data=data, timeout=30)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"SBank authentication failed: {str(e)}")

    def get_accounts(self, access_token):
        url = f"{self.base_url}/v1/accounts"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }

        try:
            response = requests.get(url, headers=headers, timeout=30)
            response.raise_for_status()
            return response.json().get('accounts', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get accounts from SBank: {str(e)}")

    def get_transactions(self, access_token, account_id, from_date=None, to_date=None):
        url = f"{self.base_url}/v1/accounts/{account_id}/transactions"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        params = {}
        if from_date:
            params['fromDate'] = from_date
        if to_date:
            params['toDate'] = to_date

        try:
            response = requests.get(url, headers=headers, params=params, timeout=30)
            response.raise_for_status()
            return response.json().get('transactions', [])
        except requests.RequestException as e:
            raise Exception(f"Failed to get transactions from SBank: {str(e)}")


class BankService:
    @staticmethod
    def get_bank_api(bank_name):
        banks = {
            'vbank': VBankAPI,
            'abank': ABankAPI,
            'sbank': SBankAPI
        }

        if bank_name not in banks:
            raise ValueError(f"Unsupported bank: {bank_name}")

        return banks[bank_name]()

    @staticmethod
    def sync_user_data(user):
        """Синхронизация данных пользователя со всеми подключенными банками"""
        connections = BankConnection.objects.filter(user=user, is_active=True)

        for connection in connections:
            try:
                bank_api = BankService.get_bank_api(connection.bank_name)

                # Обновление токена при необходимости
                if not connection.access_token:
                    auth_data = bank_api.authenticate(connection.login, connection.secret_key)
                    connection.access_token = auth_data['access_token']
                    connection.refresh_token = auth_data.get('refresh_token', '')
                    connection.save()

                # Синхронизация счетов
                accounts_data = bank_api.get_accounts(connection.access_token)
                BankService._sync_accounts(connection, accounts_data)

                # Синхронизация транзакций
                for account in connection.account_set.all():
                    transactions_data = bank_api.get_transactions(
                        connection.access_token,
                        account.account_id
                    )
                    BankService._sync_transactions(account, transactions_data)

            except Exception as e:
                print(f"Error syncing {connection.bank_name} for user {user.username}: {str(e)}")

    @staticmethod
    def _sync_accounts(connection, accounts_data):
        for account_data in accounts_data:
            Account.objects.update_or_create(
                connection=connection,
                account_id=account_data['id'],
                defaults={
                    'account_number': account_data.get('accountNumber', ''),
                    'account_type': account_data.get('accountType', 'checking'),
                    'balance': account_data.get('balance', {}).get('amount', 0),
                    'currency': account_data.get('balance', {}).get('currency', 'RUB'),
                    'name': account_data.get('name', ''),
                    'is_active': account_data.get('status', 'enabled') == 'enabled'
                }
            )

    @staticmethod
    def _sync_transactions(account, transactions_data):
        for transaction_data in transactions_data:
            amount = transaction_data.get('amount', {}).get('amount', 0)
            transaction_type = 'income' if float(amount) >= 0 else 'expense'

            Transaction.objects.update_or_create(
                account=account,
                transaction_id=transaction_data['id'],
                defaults={
                    'amount': abs(float(amount)),
                    'currency': transaction_data.get('amount', {}).get('currency', 'RUB'),
                    'transaction_date': transaction_data.get('bookingDate', ''),
                    'description': transaction_data.get('remittanceInformation', ''),
                    'transaction_type': transaction_type,
                    'counterparty': transaction_data.get('counterparty', {}).get('name', '')
                }
            )