# from django.db import models
# from django.contrib.auth.models import User
#
#
# class Bank(models.Model):
#     name = models.CharField(max_length=100)
#     api_url = models.URLField()
#     client_id = models.CharField(max_length=200)
#     client_secret = models.CharField(max_length=200)
#
#     def __str__(self):
#         return self.name
#
#
# class Consent(models.Model):
#     STATUS_CHOICES = [
#         ('active', 'Активно'),
#         ('expired', 'Истекло'),
#         ('revoked', 'Отозвано'),
#     ]
#
#     user = models.ForeignKey(User, on_delete=models.CASCADE)
#     bank = models.ForeignKey(Bank, on_delete=models.CASCADE)
#     consent_id = models.CharField(max_length=200)
#     status = models.CharField(max_length=20, choices=STATUS_CHOICES)
#     created_at = models.DateTimeField(auto_now_add=True)
#     expires_at = models.DateTimeField()
#
#     class Meta:
#         unique_together = ['user', 'bank']
#
#
# class Account(models.Model):
#     consent = models.ForeignKey(Consent, on_delete=models.CASCADE)
#     account_id = models.CharField(max_length=200)
#     iban = models.CharField(max_length=34)
#     currency = models.CharField(max_length=3, default='RUB')
#     balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
#     available_balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
#     name = models.CharField(max_length=200)
#     product = models.CharField(max_length=200, blank=True)
#
#     class Meta:
#         unique_together = ['consent', 'account_id']
#
#
# class Transaction(models.Model):
#     TYPE_CHOICES = [
#         ('debit', 'Расход'),
#         ('credit', 'Доход'),
#     ]
#
#     CATEGORY_CHOICES = [
#         ('food', 'Еда'),
#         ('transport', 'Транспорт'),
#         ('entertainment', 'Развлечения'),
#         ('utilities', 'Коммунальные услуги'),
#         ('health', 'Здоровье'),
#         ('education', 'Образование'),
#         ('other', 'Другое'),
#     ]
#
#     account = models.ForeignKey(Account, on_delete=models.CASCADE)
#     transaction_id = models.CharField(max_length=200)
#     amount = models.DecimalField(max_digits=15, decimal_places=2)
#     currency = models.CharField(max_length=3, default='RUB')
#     type = models.CharField(max_length=10, choices=TYPE_CHOICES)
#     category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
#     booking_date = models.DateTimeField()
#     value_date = models.DateTimeField(null=True, blank=True)
#     creditor_name = models.CharField(max_length=200, blank=True)
#     debtor_name = models.CharField(max_length=200, blank=True)
#     description = models.TextField(blank=True)
#
#     class Meta:
#         unique_together = ['account', 'transaction_id']
#         ordering = ['-booking_date']
#
# from django.db import models
# from django.contrib.auth.models import User
#
#
# class Bank(models.Model):
#     name = models.CharField(max_length=100)
#     api_url = models.URLField(blank=True)
#     client_id = models.CharField(max_length=200, blank=True)
#     client_secret = models.CharField(max_length=200, blank=True)
#
#     def __str__(self):
#         return self.name
#
#
# class Consent(models.Model):
#     STATUS_CHOICES = [
#         ('active', 'Активно'),
#         ('expired', 'Истекло'),
#         ('revoked', 'Отозвано'),
#     ]
#
#     user = models.ForeignKey(User, on_delete=models.CASCADE)
#     bank = models.ForeignKey(Bank, on_delete=models.CASCADE)
#     consent_id = models.CharField(max_length=200)
#     status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
#     created_at = models.DateTimeField(auto_now_add=True)
#     expires_at = models.DateTimeField()
#
#     class Meta:
#         unique_together = ['user', 'bank']
#
#
# class Account(models.Model):
#     consent = models.ForeignKey(Consent, on_delete=models.CASCADE)
#     account_id = models.CharField(max_length=200)
#     iban = models.CharField(max_length=34)
#     currency = models.CharField(max_length=3, default='RUB')
#     balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
#     available_balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
#     name = models.CharField(max_length=200)
#     product = models.CharField(max_length=200, blank=True)
#
#     class Meta:
#         unique_together = ['consent', 'account_id']
#
#
# class Transaction(models.Model):
#     TYPE_CHOICES = [
#         ('debit', 'Расход'),
#         ('credit', 'Доход'),
#     ]
#
#     CATEGORY_CHOICES = [
#         ('food', 'Еда'),
#         ('transport', 'Транспорт'),
#         ('entertainment', 'Развлечения'),
#         ('utilities', 'Коммунальные услуги'),
#         ('health', 'Здоровье'),
#         ('education', 'Образование'),
#         ('other', 'Другое'),
#     ]
#
#     account = models.ForeignKey(Account, on_delete=models.CASCADE)
#     transaction_id = models.CharField(max_length=200)
#     amount = models.DecimalField(max_digits=15, decimal_places=2)
#     currency = models.CharField(max_length=3, default='RUB')
#     type = models.CharField(max_length=10, choices=TYPE_CHOICES)
#     category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='other')
#     booking_date = models.DateTimeField()
#     value_date = models.DateTimeField(null=True, blank=True)
#     creditor_name = models.CharField(max_length=200, blank=True)
#     debtor_name = models.CharField(max_length=200, blank=True)
#     description = models.TextField(blank=True)
#
#     class Meta:
#         unique_together = ['account', 'transaction_id']
#         ordering = ['-booking_date']

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal


class User(AbstractUser):
    secret_key = models.CharField(max_length=255, blank=True)

    def __str__(self):
        return self.username


class BankConnection(models.Model):
    BANK_CHOICES = [
        ('vbank', 'V Bank'),
        ('abank', 'A Bank'),
        ('sbank', 'S Bank'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    bank_name = models.CharField(max_length=10, choices=BANK_CHOICES)
    login = models.CharField(max_length=255)
    secret_key = models.CharField(max_length=255)
    access_token = models.TextField(blank=True)
    refresh_token = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'bank_name']


class Account(models.Model):
    ACCOUNT_TYPES = [
        ('checking', 'Расчетный счет'),
        ('savings', 'Сберегательный счет'),
        ('credit', 'Кредитный счет'),
    ]

    connection = models.ForeignKey(BankConnection, on_delete=models.CASCADE)
    account_id = models.CharField(max_length=255)
    account_number = models.CharField(max_length=50)
    account_type = models.CharField(max_length=20, choices=ACCOUNT_TYPES)
    balance = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default='RUB')
    name = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ['connection', 'account_id']


class Transaction(models.Model):
    TRANSACTION_TYPES = [
        ('income', 'Доход'),
        ('expense', 'Расход'),
        ('transfer', 'Перевод'),
    ]

    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    transaction_id = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, default='RUB')
    transaction_date = models.DateTimeField()
    description = models.TextField()
    category = models.CharField(max_length=100, blank=True)
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)
    counterparty = models.CharField(max_length=255, blank=True)

    class Meta:
        unique_together = ['account', 'transaction_id']
        ordering = ['-transaction_date']


class Consent(models.Model):
    CONSENT_STATUS = [
        ('active', 'Активно'),
        ('expired', 'Истекло'),
        ('revoked', 'Отозвано'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    bank_name = models.CharField(max_length=10)
    consent_id = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=CONSENT_STATUS, default='active')
    expiration_date = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    permissions = models.JSONField(default=list)

    class Meta:
        unique_together = ['user', 'consent_id']