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
                'account_prefix': 'acc-'
            },
            'ABank': {
                'auth_url': 'https://abank.open.bankingapi.ru/auth/bank-token',
                'api_base_url': 'https://abank.open.bankingapi.ru/api',
                'account_prefix': 'acc-'  # ABank использует тот же формат
            },
            'SBank': {
                'auth_url': 'https://sbank.open.bankingapi.ru/auth/bank-token',
                'api_base_url': 'https://sbank.open.bankingapi.ru/api',
                'account_prefix': 'acc-'  # SBank использует тот же формат
            }
        }

    def get_transactions_history(self, user_bank_credentials, from_date=None, to_date=None, 
                               account_id=None, page=1, limit=50, get_all_pages=False):
        """
        Получение истории транзакций с учетом особенностей всех банков
        """
        if from_date is None:
            from_date = datetime.now() - timedelta(days=30)
        if to_date is None:
            to_date = datetime.now()
            
        res_data = {
            'transactions': [],
            'total_income': 0,
            'total_expenses': 0,
            'transactions_count': 0,
            'pagination': {
                'current_page': page,
                'limit': limit,
                'total_pages': 1
            },
            'period_analysis': {
                'start_date': from_date,
                'end_date': to_date
            },
            'bank_status': {}  # Статус подключения к каждому банку
        }
        
        all_transactions = []
        
        for bank_name, credentials in user_bank_credentials.items():
            if bank_name in self.banks_config and credentials:
                try:
                    bank_transactions = self._get_bank_transactions_history(
                        bank_name, credentials, from_date, to_date, account_id, page, limit, get_all_pages
                    )
                    
                    if bank_transactions:
                        all_transactions.extend(bank_transactions)
                        res_data['bank_status'][bank_name] = {
                            'status': 'success',
                            'transactions_count': len(bank_transactions)
                        }
                    else:
                        res_data['bank_status'][bank_name] = {
                            'status': 'no_data',
                            'transactions_count': 0
                        }
                        
                except Exception as e:
                    print(f"Error processing {bank_name}: {e}")
                    res_data['bank_status'][bank_name] = {
                        'status': 'error',
                        'error_message': str(e)
                    }
        
        # Анализ транзакций
        if all_transactions:
            analyzed_data = self._analyze_transactions_data(all_transactions)
            res_data.update(analyzed_data)
            res_data['transactions'] = all_transactions
            
        return res_data

    def _get_bank_transactions_history(self, bank_name, credentials, from_date, to_date, 
                                     account_id, page, limit, get_all_pages):
        """Получение транзакций из конкретного банка с обработкой ошибок 404"""
        try:
            bank_token = self._get_bank_token_live(bank_name)
            if not bank_token:
                print(f"Failed to get token for {bank_name}")
                return None

            # Если указан конкретный счет
            if account_id:
                transactions = self._get_account_transactions(
                    bank_name, bank_token, credentials, account_id, from_date, to_date, page, limit, get_all_pages
                )
                return transactions
            else:
                # Получаем транзакции по всем счетам банка
                transactions = self._get_all_accounts_transactions(
                    bank_name, bank_token, credentials, from_date, to_date, page, limit, get_all_pages
                )
                return transactions

        except Exception as e:
            print(f"Error getting transactions history from {bank_name}: {e}")
            return None

    def _get_all_accounts_transactions(self, bank_name, bank_token, credentials, 
                                     from_date, to_date, page, limit, get_all_pages):
        """Получение транзакций по всем счетам банка с обработкой 404"""
        try:
            # Сначала получаем список счетов
            accounts_data = self._get_bank_accounts_list(bank_name, bank_token, credentials)
            if not accounts_data or not accounts_data.get('accounts'):
                print(f"No accounts found for {bank_name}")
                return None
            
            all_transactions = []
            successful_accounts = 0
            
            for account in accounts_data['accounts']:
                account_id = account.get('account_id')
                if account_id:
                    try:
                        account_transactions = self._get_account_transactions(
                            bank_name, bank_token, credentials, account_id, from_date, to_date, page, limit, get_all_pages
                        )
                        if account_transactions:
                            all_transactions.extend(account_transactions)
                            successful_accounts += 1
                    except Exception as e:
                        print(f"Error getting transactions for account {account_id} in {bank_name}: {e}")
                        continue
            
            print(f"Successfully processed {successful_accounts} accounts in {bank_name}")
            return all_transactions
            
        except Exception as e:
            print(f"Error getting all accounts transactions from {bank_name}: {e}")
            return None

    def _get_bank_accounts_list(self, bank_name, bank_token, credentials):
        """Получение списка счетов для банка"""
        try:
            # Пробуем через согласие
            accounts_data = self._get_accounts_via_consent(bank_name, bank_token, credentials)
            if accounts_data:
                return accounts_data
            
            # Пробуем прямую аутентификацию
            accounts_data = self._get_accounts_direct_auth(bank_name, credentials)
            return accounts_data
            
        except Exception as e:
            print(f"Error getting accounts list from {bank_name}: {e}")
            return None

    def _get_accounts_via_consent(self, bank_name, bank_token, credentials):
        """Получение счетов через согласие"""
        try:
            consent_id = self._create_accounts_consent(bank_name, bank_token, credentials.get('client_id'))
            if not consent_id:
                return None

            accounts_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'X-Consent-Id': consent_id,
                'Content-Type': 'application/json',
                'accept': 'application/json'
            }

            params = {'client_id': credentials.get('client_id')}
            response = requests.get(accounts_url, headers=headers, params=params)

            if response.status_code == 200:
                return response.json()
            else:
                print(f"API Error getting accounts from {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Error in consent accounts for {bank_name}: {e}")
            return None

    def _get_accounts_direct_auth(self, bank_name, credentials):
        """Получение счетов через прямую аутентификацию"""
        try:
            client_token = self._get_client_token_live(bank_name, credentials)
            if not client_token:
                return None

            accounts_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts"
            headers = {
                'Authorization': f'Bearer {client_token}',
                'Content-Type': 'application/json',
                'accept': 'application/json'
            }

            response = requests.get(accounts_url, headers=headers)

            if response.status_code == 200:
                return response.json()
            else:
                print(f"API Error getting accounts from {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Error in direct auth accounts for {bank_name}: {e}")
            return None

    def _create_accounts_consent(self, bank_name, bank_token, client_id):
        """Создание согласия для доступа к счетам"""
        try:
            consent_url = f"{self.banks_config[bank_name]['api_base_url']}/account-consents"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'Content-Type': 'application/json'
            }

            consent_data = {
                'client_id': client_id,
                'permissions': ['accounts', 'balances'],
                'expires_in': 3600
            }

            response = requests.post(consent_url, json=consent_data, headers=headers)
            
            if response.status_code == 200:
                return response.json().get('consent_id')
            else:
                print(f"Error creating accounts consent for {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Exception creating accounts consent for {bank_name}: {e}")
            return None

    def _get_account_transactions(self, bank_name, bank_token, credentials, account_id,
                                from_date, to_date, page, limit, get_all_pages):
        """Получение транзакций по счету с обработкой 404"""
        transactions = []
        current_page = page
        
        while True:
            try:
                # Пробуем получить через согласие
                page_transactions = self._get_transactions_via_consent(
                    bank_name, bank_token, credentials, account_id, from_date, to_date, current_page, limit
                )
                
                if not page_transactions:
                    # Пробуем прямую аутентификацию
                    page_transactions = self._get_transactions_direct_auth(
                        bank_name, credentials, account_id, from_date, to_date, current_page, limit
                    )
                
                if page_transactions is not None:
                    if page_transactions:  # Если есть транзакции
                        transactions.extend(page_transactions)
                    
                    # Проверяем, нужно ли получать все страницы
                    if not get_all_pages or (page_transactions and len(page_transactions) < limit):
                        break
                    current_page += 1
                else:
                    # Если page_transactions is None (ошибка), прерываем
                    break
                    
            except Exception as e:
                print(f"Error getting transactions page {current_page} for account {account_id}: {e}")
                break
        
        return transactions

    def _get_transactions_via_consent(self, bank_name, bank_token, credentials, account_id,
                                    from_date, to_date, page, limit):
        """Получение транзакций через согласие с обработкой 404"""
        try:
            consent_id = self._create_transactions_consent_live(bank_name, bank_token, credentials.get('client_id'))
            if not consent_id:
                return None

            transactions_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts/{account_id}/transactions"
            headers = {
                'Authorization': f'Bearer {bank_token}',
                'X-Requesting-Bank': self.team_client_id,
                'X-Consent-Id': consent_id,
                'Content-Type': 'application/json',
                'accept': 'application/json'
            }

            params = {
                'page': page,
                'limit': min(limit, 500),
                'from_booking_date_time': from_date.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'to_booking_date_time': to_date.strftime('%Y-%m-%dT%H:%M:%SZ')
            }

            response = requests.get(transactions_url, headers=headers, params=params)
            
            if response.status_code == 200:
                data = response.json()
                return self._process_transactions_response(data, bank_name, account_id)
            elif response.status_code == 404:
                print(f"Account {account_id} not found in {bank_name}")
                return []  # Возвращаем пустой список вместо None
            else:
                print(f"API Error in consent transactions for {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Error in consent transactions for {bank_name}: {e}")
            return None

    def _get_transactions_direct_auth(self, bank_name, credentials, account_id,
                                   from_date, to_date, page, limit):
        """Получение транзакций через прямую аутентификацию с обработкой 404"""
        try:
            client_token = self._get_client_token_live(bank_name, credentials)
            if not client_token:
                return None

            transactions_url = f"{self.banks_config[bank_name]['api_base_url']}/accounts/{account_id}/transactions"
            headers = {
                'Authorization': f'Bearer {client_token}',
                'Content-Type': 'application/json',
                'accept': 'application/json'
            }

            params = {
                'page': page,
                'limit': min(limit, 500),
                'from_booking_date_time': from_date.strftime('%Y-%m-%dT%H:%M:%SZ'),
                'to_booking_date_time': to_date.strftime('%Y-%m-%dT%H:%M:%SZ')
            }

            response = requests.get(transactions_url, headers=headers, params=params)
            
            if response.status_code == 200:
                data = response.json()
                return self._process_transactions_response(data, bank_name, account_id)
            elif response.status_code == 404:
                print(f"Account {account_id} not found in {bank_name}")
                return []  # Возвращаем пустой список вместо None
            else:
                print(f"API Error in direct auth transactions for {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Error in direct auth transactions for {bank_name}: {e}")
            return None

    def _process_transactions_response(self, data, bank_name, account_id):
        """Обработка ответа с транзакциями"""
        transactions = []
        
        # Обрабатываем разные форматы ответа
        if isinstance(data, list):
            transactions_list = data
        elif isinstance(data, dict):
            transactions_list = data.get('transactions', [])
        else:
            return transactions
        
        for transaction in transactions_list:
            processed_tx = self._process_single_transaction(transaction, bank_name, account_id)
            if processed_tx:
                transactions.append(processed_tx)
        
        return transactions
    
    def _extract_transaction_amount(self, transaction_data):
        """
        Извлечение суммы транзакции из данных транзакции
        Обрабатывает различные форматы данных от разных банков
        """
        try:
            # Проверяем различные возможные структуры данных
            
            # 1. Прямое поле amount
            if 'amount' in transaction_data and transaction_data['amount'] is not None:
                return float(transaction_data['amount'])
            
            # 2. Вложенная структура transactionAmount
            if 'transactionAmount' in transaction_data:
                amount_data = transaction_data['transactionAmount']
                if isinstance(amount_data, dict) and 'amount' in amount_data:
                    return float(amount_data['amount'])
            
            # 3. Структура с balance после транзакции
            if 'balanceAfterTransaction' in transaction_data:
                balance_data = transaction_data['balanceAfterTransaction']
                if isinstance(balance_data, dict) and 'amount' in balance_data:
                    return float(balance_data['amount'])
            
            # 4. Поле amount в currency объекте
            if 'currency' in transaction_data and isinstance(transaction_data['currency'], dict):
                currency_data = transaction_data['currency']
                if 'amount' in currency_data:
                    return float(currency_data['amount'])
            
            # 5. Для VBank специфичная структура
            if 'transaction' in transaction_data and isinstance(transaction_data['transaction'], dict):
                transaction_detail = transaction_data['transaction']
                if 'amount' in transaction_detail:
                    return float(transaction_detail['amount'])
            
            # 6. Пробуем найти любое поле, содержащее 'amount'
            for key, value in transaction_data.items():
                if 'amount' in key.lower() and isinstance(value, (int, float, str)):
                    try:
                        return float(value)
                    except (ValueError, TypeError):
                        continue
            
            print(f"Could not extract amount from transaction: {transaction_data.get('transactionId', 'unknown')}")
            return 0.0
            
        except (ValueError, TypeError, KeyError) as e:
            print(f"Error extracting transaction amount: {e}")
            return 0.0

    def _determine_transaction_type(self, transaction, amount):
        """
        Определение типа транзакции (доход/расход)
        Учитывает различные способы обозначения типа в разных банках
        """
        try:
            # 1. Анализ по знаку суммы (общепринятый подход)
            if amount > 0:
                return 'income'
            elif amount < 0:
                return 'expense'
            
            # 2. Поле creditDebitIndicator (стандарт Open Banking)
            credit_debit = transaction.get('creditDebitIndicator', '').lower()
            if credit_debit == 'credit':
                return 'income'
            elif credit_debit == 'debit':
                return 'expense'
            
            # 3. Поле type или transactionType
            tx_type = transaction.get('type', '').lower() or transaction.get('transactionType', '').lower()
            
            # Доходные типы операций
            income_keywords = [
                'credit', 'income', 'deposit', 'incoming', 'transfer_in', 
                'refund', 'cashback', 'reward', 'interest', 'salary',
                'payment_received', 'receipt', 'topup', 'replenishment'
            ]
            
            # Расходные типы операций
            expense_keywords = [
                'debit', 'expense', 'withdrawal', 'outgoing', 'transfer_out',
                'payment', 'purchase', 'purchase', 'withdraw', 'fee',
                'commission', 'charge', 'bill', 'subscription'
            ]
            
            # Проверяем наличие ключевых слов в типе транзакции
            for keyword in income_keywords:
                if keyword in tx_type:
                    return 'income'
            
            for keyword in expense_keywords:
                if keyword in tx_type:
                    return 'expense'
            
            # 4. Анализ описания транзакции
            description = transaction.get('description', '').lower() or transaction.get('remittanceInfo', '').lower()
            
            # Ключевые слова в описании для доходов
            income_desc_keywords = [
                'зачисление', 'поступление', 'возврат', 'кэшбэк', 'начисление',
                'перевод от', 'пополнение', 'рефинансирование', 'дивиденды',
                'зарплата', 'пенсия', 'стипендия', 'возмещение'
            ]
            
            # Ключевые слова в описании для расходов
            expense_desc_keywords = [
                'списание', 'оплата', 'покупка', 'снятие', 'перевод',
                'комиссия', 'платеж', 'абонентская', 'подписка', 'штраф',
                'налог', 'страховка', 'аренда', 'жкх', 'интернет', 'мобильная'
            ]
            
            for keyword in income_desc_keywords:
                if keyword in description:
                    return 'income'
            
            for keyword in expense_desc_keywords:
                if keyword in description:
                    return 'expense'
            
            # 5. Анализ по контрагенту (если есть)
            counterparty = transaction.get('counterparty', {})
            if isinstance(counterparty, dict):
                counterparty_name = counterparty.get('name', '').lower()
                
                # Обычно доходы приходят от работодателей, государственных органов и т.д.
                income_counterparties = [
                    'employer', 'company', 'employer', 'government', 'tax',
                    'работодатель', 'компания', 'государство', 'налоговая'
                ]
                
                for cp_keyword in income_counterparties:
                    if cp_keyword in counterparty_name:
                        return 'income'
            
            # 6. Поле direction (некоторые банки используют)
            direction = transaction.get('direction', '').lower()
            if direction in ['in', 'incoming', 'received']:
                return 'income'
            elif direction in ['out', 'outgoing', 'sent']:
                return 'expense'
            
            # 7. Если все методы не помогли, используем эвристику на основе поля bookingDate vs valueDate
            # (обычно для расходов bookingDate раньше valueDate)
            booking_date = transaction.get('bookingDate')
            value_date = transaction.get('valueDate')
            
            if booking_date and value_date:
                try:
                    # Пытаемся сравнить даты
                    from datetime import datetime
                    booking_dt = datetime.fromisoformat(booking_date.replace('Z', '+00:00'))
                    value_dt = datetime.fromisoformat(value_date.replace('Z', '+00:00'))
                    
                    if booking_dt < value_dt:
                        return 'expense'  # Обычно расходы бронируются раньше
                    elif booking_dt > value_dt:
                        return 'income'   # Обычно доходы бронируются позже
                except (ValueError, TypeError):
                    pass
            
            # Если не удалось определить, считаем неизвестным
            print(f"Could not determine transaction type for: {transaction.get('transactionId', 'unknown')}")
            return 'unknown'
            
        except Exception as e:
            print(f"Error determining transaction type: {e}")
            return 'unknown'

    def _get_bank_token_live(self, bank_name):
        """Получение банковского токена"""
        auth_url = self.banks_config[bank_name]['auth_url']

        try:
            response = requests.post(
                auth_url,
                data={
                    'client_id': self.team_client_id,
                    'client_secret': self.team_client_secret,
                    'grant_type': 'client_credentials'
                },
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            response.raise_for_status()
            return response.json().get('access_token')
        except Exception as e:
            print(f"Error getting bank token for {bank_name}: {e}")
            return None

    def _get_client_token_live(self, bank_name, credentials):
        """Получение клиентского токена"""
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

    def _create_transactions_consent_live(self, bank_name, bank_token, client_id):
        """Создание согласия для транзакций"""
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
                'expires_in': 3600,
                'transaction_history_days': 90
            }

            response = requests.post(consent_url, json=consent_data, headers=headers)
            
            if response.status_code == 200:
                return response.json().get('consent_id')
            else:
                print(f"Error creating transactions consent for {bank_name}: {response.status_code} - {response.text}")
                return None

        except Exception as e:
            print(f"Exception creating transactions consent for {bank_name}: {e}")
            return None
    
    def _analyze_transactions_data(self, transactions):
        """Анализ транзакций для расчета доходов и расходов"""
        total_income = 0
        total_expenses = 0
        
        # Анализ по дням, категориям и типам
        daily_data = {}
        category_data = {'income': {}, 'expense': {}}
        
        for transaction in transactions:
            amount = transaction['amount']
            tx_type = transaction['type']
            category = transaction['category']
            date_str = transaction['date'][:10] if transaction['date'] else 'unknown'
            
            # Суммируем доходы и расходы
            if tx_type == 'income':
                total_income += amount
            elif tx_type == 'expense':
                total_expenses += abs(amount)
            
            # Агрегируем по дням
            if date_str not in daily_data:
                daily_data[date_str] = {'income': 0, 'expense': 0}
            
            if tx_type == 'income':
                daily_data[date_str]['income'] += amount
            elif tx_type == 'expense':
                daily_data[date_str]['expense'] += abs(amount)
            
            # Агрегируем по категориям
            if tx_type in category_data:
                if category not in category_data[tx_type]:
                    category_data[tx_type][category] = 0
                category_data[tx_type][category] += abs(amount)
        
        # Расчет средней статистики
        days_with_data = len(daily_data)
        avg_daily_income = total_income / days_with_data if days_with_data > 0 else 0
        avg_daily_expense = total_expenses / days_with_data if days_with_data > 0 else 0
        
        return {
            'total_income': total_income,
            'total_expenses': total_expenses,
            'net_flow': total_income - total_expenses,
            'daily_data': daily_data,
            'category_data': category_data,
            'transactions_count': len(transactions),
            'avg_daily_income': avg_daily_income,
            'avg_daily_expense': avg_daily_expense
        }
    def _process_single_transaction(self, transaction, bank_name, account_id):
        """Обработка одной транзакции"""
        try:
            amount = self._extract_transaction_amount(transaction)
            transaction_type = self._determine_transaction_type(transaction, amount)
            
            return {
                'bank': bank_name,
                'account_id': account_id,
                'transaction_id': transaction.get('transactionId'),
                'amount': amount,
                'type': transaction_type,
                'currency': transaction.get('currency', 'RUB'),
                'date': transaction.get('bookingDate'),
                'description': transaction.get('remittanceInfo', ''),
                'category': transaction.get('category', 'other'),
                'counterparty': transaction.get('counterparty', {}),
                'status': transaction.get('status', 'completed')
            }
        except Exception as e:
            print(f"Error processing transaction: {e}")
            return None

    def get_live_financial_overview(self, user_bank_credentials):
        """
        Получение агрегированных данных в реальном времени
        user_bank_credentials: {
            'VBank': {'username': '...', 'password': '...', 'client_id': '...'},
            'ABank': {'username': '...', 'password': '...', 'client_id': '...'},
            'SBank': {'username': '...', 'password': '...', 'client_id': '...'}
        }
        """
        res_data = {
            'sum_balance': 0,
            'count_accounts': 0,
            'common_income': 0,
            'common_expenses': 0,
            'accounts': [],
            'connected_banks': 0
        }

        for bank_name, credentials in user_bank_credentials.items():
            if bank_name in self.banks_config and credentials:
                bank_data = self._get_bank_data_live(bank_name, credentials)
                if bank_data:
                    self._merge_data(res_data, bank_data)
                    res_data['connected_banks'] += 1

        return res_data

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
        return 0.0

    def _merge_data(self, res_data, new_data):
        """Объединение данных"""
        res_data['sum_balance'] += new_data['sum_balance']
        res_data['count_accounts'] += new_data['count_accounts']
        res_data['accounts'].extend(new_data['accounts'])

    

        