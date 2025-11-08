from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from main.models import Consent, Account, Transaction
from main.services import BankAPIService


class Command(BaseCommand):
    help = 'Синхронизация данных с банками'

    def handle(self, *args, **options):
        active_consents = Consent.objects.filter(status='active')

        for consent in active_consents:
            try:
                bank_service = BankAPIService(consent.bank.name.lower())
                access_token = bank_service.get_access_token(
                    consent.bank.client_id,
                    consent.bank.client_secret
                )

                # Синхронизация счетов
                accounts_data = bank_service.get_accounts(access_token, consent.consent_id)
                for account_data in accounts_data:
                    Account.objects.update_or_create(
                        consent=consent,
                        account_id=account_data['accountId'],
                        defaults={
                            'iban': account_data.get('iban', ''),
                            'currency': account_data.get('currency', 'RUB'),
                            'balance': account_data.get('balance', {}).get('amount', 0),
                            'name': account_data.get('name', ''),
                            'product': account_data.get('product', ''),
                        }
                    )

                # Синхронизация транзакций
                accounts = Account.objects.filter(consent=consent)
                for account in accounts:
                    transactions_data = bank_service.get_transactions(
                        access_token, consent.consent_id, account.account_id
                    )

                    for tx_data in transactions_data:
                        Transaction.objects.update_or_create(
                            account=account,
                            transaction_id=tx_data['transactionId'],
                            defaults={
                                'amount': tx_data['transactionAmount']['amount'],
                                'currency': tx_data['transactionAmount']['currency'],
                                'type': 'credit' if float(tx_data['transactionAmount']['amount']) > 0 else 'debit',
                                'booking_date': tx_data['bookingDate'],
                                'value_date': tx_data.get('valueDate'),
                                'creditor_name': tx_data.get('creditorName', ''),
                                'debtor_name': tx_data.get('debtorName', ''),
                                'description': tx_data.get('remittanceInformationUnstructured', ''),
                            }
                        )

                self.stdout.write(
                    self.style.SUCCESS(f'Successfully synced data for {consent.bank.name}')
                )

            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f'Error syncing {consent.bank.name}: {str(e)}')
                )