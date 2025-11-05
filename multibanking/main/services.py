import requests
from django.conf import settings
from datetime import datetime, timedelta

class LiveBankAggregator:
    def __init__(self, team_client_id, team_client_secret):
        self.team_client_id = team_client_id
        self.team_client_secret = team_client_secret
        self.banks_config = {
            'VBank': {
                'auth_url': 'https://vbank.open.bankingapi.ru/auth/bank-token',
                'api_base_url': 'https://vbank.open.bankingapi.ru/api',
            },
            'ABank': {
                'auth_url': 'https://abank.open.bankingapi.ru/auth/bank-token', 
                'api_base_url': 'https://abank.open.bankingapi.ru/api',
            },
            'SBank': {
                'auth_url': 'https://sbank.open.bankingapi.ru/auth/bank-token',
                'api_base_url': 'https://sbank.open.bankingapi.ru/api',
            }
        }
    
    def get_live_financial_overview(self, user_bank_credentials):
        """
        Получение агрегированных данных в реальном времени
        user_bank_credentials: {
            'VBank': {'username': '...', 'password': '...', 'client_id': '...'},
            'ABank': {'username': '...', 'password': '...', 'client_id': '...'},
            'SBank': {'username': '...', 'password': '...', 'client_id': '...'}
        }
        """
        total_data = {
            'total_balance': 0,
            'total_accounts': 0,
            'total_income': 0,
            'total_expenses': 0,
            'accounts': [],
            'connected_banks': 0
        }
        
        for bank_name, credentials in user_bank_credentials.items():
            if bank_name in self.banks_config and credentials:
                bank_data = self._get_bank_data_live(bank_name, credentials)
                if bank_data:
                    self._merge_data(total_data, bank_data)
                    total_data['connected_banks'] += 1
        
        return total_data
    
    def _get_bank_data_live(self, bank_name, credentials):
        """Получение данных из банка в реальном времени"""
        try:
            # 1. Получаем банковский токен
            bank_token = self._get_bank_token_live(bank_name)
            if not bank_token:
                return None
            
            # 2. Пробуем получить данные через согласие (межбанк)
            bank_data = self._get_data_via_consent(bank_name, bank_token, credentials)
            if bank_data:
                return bank_data
            
            # 3. Если согласия нет, пробуем прямую аутентификацию
            return self._get_data_direct_auth(bank_name, credentials)
            
        except Exception as e:
            print(f"Error getting live data from {bank_name}: {e}")
            return None
    
    def _get_bank_token_live(self, bank_name):
        """Получение банковского токена в реальном времени"""
        auth_url = self.banks_config[bank_name]['auth_url']
        
        try:
            response = requests.post(
                auth_url,
                params={
                    'client_id': self.team_client_id,
                    'client_secret': self.team_client_secret
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            response.raise_for_status()
            return response.json().get('access_token')
        except Exception as e:
            print(f"Error getting bank token for {bank_name}: {e}")
            return None
    
    def _get_data_via_consent(self, bank_name, bank_token, credentials):
        """Получение данных через межбанковское согласие"""
        try:
            # Создаем согласие
            consent_id = self._create_consent_live(bank_name, bank_token, credentials['client_id'])
            if not consent_id:
                return None
            
            # Запрашиваем счета с согласием
            accounts_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'X-Consent-Id': consent_id,
                'Content-Type': 'application/json'
            }
            
            params = {'client_id': credentials['client_id']}
            response = requests.get(accounts_url, headers=headers, params=params)
            
            if response.status_code == 200:
                accounts_data = response.json()
                return self._process_accounts_data(accounts_data, bank_name)
            
        except Exception as e:
            print(f"Error in consent flow for {bank_name}: {e}")
        
        return None
    
    def _create_consent_live(self, bank_name, bank_token, client_id):
        """Создание согласия в реальном времени"""
        try:
            consent_url = f"{self.banks_config[bank_name]['api_base_url']}/account-consents"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'Content-Type': 'application/json'
            }
            
            consent_data = {
                'client_id': client_id,
                'permissions': ['accounts', 'balances', 'transactions'],
                'expires_in': 3600  # 1 час
            }
            
            response = requests.post(consent_url, json=consent_data, headers=headers)
            response.raise_for_status()
            return response.json().get('consent_id')
            
        except Exception as e:
            print(f"Error creating consent for {bank_name}: {e}")
            return None
    
    def _get_data_direct_auth(self, bank_name, credentials):
        """Прямая аутентификация в банке (если пользователь этого банка)"""
        try:
            # Получаем клиентский токен
            client_token = self._get_client_token_live(bank_name, credentials)
            if not client_token:
                return None
            
            # Запрашиваем счета
            accounts_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts"
            headers = {
                'Authorization': f'Bearer {client_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(accounts_url, headers=headers)
            
            if response.status_code == 200:
                accounts_data = response.json()
                return self._process_accounts_data(accounts_data, bank_name)
                
        except Exception as e:
            print(f"Error in direct auth for {bank_name}: {e}")
        
        return None
    
    def _get_client_token_live(self, bank_name, credentials):
        """Получение клиентского токена для прямого доступа"""
        try:
            auth_url = f"{self.banks_config[bank_name]['api_base_url']}/auth/token"
            
            auth_data = {
                'username': credentials['username'],
                'password': credentials['password'],
                'grant_type': 'password'
            }
            
            response = requests.post(auth_url, data=auth_data)
            response.raise_for_status()
            return response.json().get('access_token')
            
        except Exception as e:
            print(f"Error getting client token for {bank_name}: {e}")
            return None
    
    def _process_accounts_data(self, accounts_data, bank_name):
        """Обработка данных счетов"""
        if not accounts_data or 'accounts' not in accounts_data:
            return None
        
        processed_data = {
            'total_balance': 0,
            'total_accounts': 0,
            'accounts': []
        }
        
        for account in accounts_data['accounts']:
            balance = self._extract_balance(account)
            
            processed_data['total_balance'] += balance
            processed_data['total_accounts'] += 1
            
            processed_data['accounts'].append({
                'bank': bank_name,
                'account_id': account.get('account_id'),
                'balance': balance,
                'currency': account.get('currency', 'RUB'),
                'type': account.get('account_type'),
                'nickname': account.get('nickname'),
                'servicer': account.get('servicer', {})
            })
        
        return processed_data
    
    def _extract_balance(self, account_data):
        """Извлечение баланса"""
        if 'balance' in account_data and 'amount' in account_data['balance']:
            return float(account_data['balance']['amount'])
        return 0.0
    
    def _merge_data(self, total_data, new_data):
        """Объединение данных"""
        total_data['total_balance'] += new_data['total_balance']
        total_data['total_accounts'] += new_data['total_accounts']
        total_data['accounts'].extend(new_data['accounts'])