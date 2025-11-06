import requests
from django.conf import settings
from datetime import datetime, timedelta

class BankAggregator:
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
            'VBank': {'username': '...', 'password': '...'},
            'ABank': {'username': '...', 'password': '...'},
            'SBank': {'username': '...', 'password': '...'}
        }
        """
        res_data = {
            'sum_balance': 0,
            'count_accounts': 0,
            'common_income': 0,
            'common_expenses': 0,
            'accounts': [],
            'connected_banks': 0,
            'errors': []
        }

        for bank_name, credentials in user_bank_credentials.items():
            if bank_name in self.banks_config and credentials.get('username'):
                print(f"🔍 Запрашиваем данные из {bank_name}...")
                bank_data = self._get_bank_data_live(bank_name, credentials)
                if bank_data:
                    self._merge_data(res_data, bank_data)
                    res_data['connected_banks'] += 1
                    print(f"✅ {bank_name}: получено {bank_data['count_accounts']} счетов")
                else:
                    error_msg = f"Не удалось получить данные из {bank_name}"
                    res_data['errors'].append(error_msg)
                    print(f"❌ {error_msg}")

        return res_data

    def _get_bank_data_live(self, bank_name, credentials):
        """Получение данных из банка в реальном времени"""
        try:
            # 1. Получаем банковский токен
            bank_token = self._get_bank_token_live(bank_name)
            if not bank_token:
                return None

            # 2. Получаем client_id для пользователя через прямую аутентификацию
            client_id = self._get_client_id_live(bank_name, credentials)
            if not client_id:
                return None

            # 3. Создаем согласие и получаем данные
            return self._get_data_via_consent(bank_name, bank_token, client_id)

        except Exception as e:
            print(f"Ошибка получения данных из {bank_name}: {e}")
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
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=10
            )
            response.raise_for_status()
            return response.json().get('access_token')
        except Exception as e:
            print(f"Ошибка получения банковского токена для {bank_name}: {e}")
            return None

    def _get_client_id_live(self, bank_name, credentials):
        """Получение client_id через аутентификацию пользователя"""
        try:
            # Используем username как client_id или генерируем на его основе
            return f"{self.team_client_id}-{credentials['username']}"
            
        except Exception as e:
            print(f"Ошибка получения client_id для {bank_name}: {e}")
            return None

    def _get_data_via_consent(self, bank_name, bank_token, client_id):
        """Получение данных через согласие"""
        try:
            # Создаем согласие
            consent_id = self._create_consent_live(bank_name, bank_token, client_id)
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

            params = {'client_id': client_id}
            response = requests.get(accounts_url, headers=headers, params=params, timeout=10)

            if response.status_code == 200:
                accounts_data = response.json()
                return self._process_accounts_data(accounts_data, bank_name)
            else:
                print(f"Ошибка запроса счетов: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Ошибка в consent flow для {bank_name}: {e}")
            return None

    def _create_consent_live(self, bank_name, bank_token, client_id):
        """Создание согласия в реальном времени"""
        try:
            consent_url = f"{self.banks_config[bank_name]['api_base_url']}/account-consents/request"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'Content-Type': 'application/json'
            }

            consent_data = {
                "client_id": client_id,
                "permissions": ["ReadAccountsDetail", "ReadBalances"],
                "reason": "Агрегация счетов для HackAPI",
                "requesting_bank": self.team_client_id,
                "requesting_bank_name": "Team 200 App"
            }

            response = requests.post(consent_url, json=consent_data, headers=headers, timeout=10)
            response.raise_for_status()
            consent_response = response.json()
            
            if consent_response.get('status') == 'approved':
                return consent_response.get('consent_id')
            else:
                print(f"Согласие не одобрено: {consent_response}")
                return None

        except Exception as e:
            print(f"Ошибка создания согласия для {bank_name}: {e}")
            return None

    def _process_accounts_data(self, accounts_data, bank_name):
        """Обработка данных счетов"""
        if not accounts_data or 'accounts' not in accounts_data:
            return None

        processed_data = {
            'sum_balance': 0,
            'count_accounts': 0,
            'accounts': []
        }

        for account in accounts_data['accounts']:
            balance = self._extract_balance(account)

            processed_data['sum_balance'] += balance
            processed_data['count_accounts'] += 1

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
        elif 'current_balance' in account_data:
            return float(account_data['current_balance'])
        return 0.0

    def _merge_data(self, res_data, new_data):
        """Объединение данных"""
        res_data['sum_balance'] += new_data['sum_balance']
        res_data['count_accounts'] += new_data['count_accounts']
        res_data['accounts'].extend(new_data['accounts'])