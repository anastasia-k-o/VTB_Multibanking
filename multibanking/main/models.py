from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal


class User(AbstractUser):
    secret_key = models.CharField(max_length=255, blank=True)

    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name='main_user_set',
        related_query_name='main_user',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name='main_user_set',
        related_query_name='main_user',
    )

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


class Payment(models.Model):
    PAYMENT_STATUS = [
        ('pending', 'Ожидает'),
        ('processing', 'В обработке'),
        ('completed', 'Завершен'),
        ('failed', 'Неудачный'),
        ('cancelled', 'Отменен'),
    ]

    PAYMENT_TYPES = [
        ('transfer', 'Перевод между счетами'),
        ('utility', 'Коммунальные платежи'),
        ('tax', 'Налоги'),
        ('other', 'Другое'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    from_account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='outgoing_payments')
    to_account_number = models.CharField(max_length=50)
    to_account_name = models.CharField(max_length=255)
    to_bank_bic = models.CharField(max_length=11, blank=True)  # БИК банка получателя
    amount = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    currency = models.CharField(max_length=3, default='RUB')
    payment_type = models.CharField(max_length=20, choices=PAYMENT_TYPES)
    description = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=PAYMENT_STATUS, default='pending')
    external_payment_id = models.CharField(max_length=255, blank=True)  # ID платежа в банке
    created_at = models.DateTimeField(auto_now_add=True)
    executed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']


class PaymentTemplate(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    to_account_number = models.CharField(max_length=50)
    to_account_name = models.CharField(max_length=255)
    to_bank_bic = models.CharField(max_length=11, blank=True)
    amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    description = models.TextField(blank=True)
    payment_type = models.CharField(max_length=20, choices=Payment.PAYMENT_TYPES)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class BankProduct(models.Model):
    PRODUCT_TYPES = [
        ('loan', 'Кредит'),
        ('deposit', 'Вклад'),
        ('investment', 'Инвестиционный продукт'),
        ('insurance', 'Страхование'),
        ('card', 'Карта'),
    ]

    LOAN_TYPES = [
        ('mortgage', 'Ипотека'),
        ('auto', 'Автокредит'),
        ('consumer', 'Потребительский кредит'),
        ('business', 'Бизнес-кредит'),
    ]

    connection = models.ForeignKey(BankConnection, on_delete=models.CASCADE)
    product_id = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    product_type = models.CharField(max_length=20, choices=PRODUCT_TYPES)
    loan_type = models.CharField(max_length=20, choices=LOAN_TYPES, blank=True, null=True)
    description = models.TextField(blank=True)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    min_amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    max_amount = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    term_min = models.IntegerField(null=True, blank=True)  # в месяцах
    term_max = models.IntegerField(null=True, blank=True)  # в месяцах
    currency = models.CharField(max_length=3, default='RUB')
    is_active = models.BooleanField(default=True)
    features = models.JSONField(default=dict)  # Дополнительные характеристики

    class Meta:
        unique_together = ['connection', 'product_id']


class UserProduct(models.Model):
    """Продукты, подключенные пользователем"""
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(BankProduct, on_delete=models.CASCADE)
    account = models.ForeignKey(Account, on_delete=models.CASCADE, null=True, blank=True)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    interest_rate = models.DecimalField(max_digits=5, decimal_places=2)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'product', 'account']


class Pocket(models.Model):
    POCKET_TYPES = [
        ('individual', 'Физическое лицо'),
        ('business', 'Индивидуальный предприниматель'),
    ]

    PERIODICITY = [
        ('monthly', 'Ежемесячно'),
        ('quarterly', 'Ежеквартально'),
        ('yearly', 'Ежегодно'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    pocket_type = models.CharField(max_length=20, choices=POCKET_TYPES)
    budget_limit = models.DecimalField(max_digits=15, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    current_spent = models.DecimalField(max_digits=15, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default='RUB')
    categories = models.JSONField(default=list)  # Список категорий для отслеживания
    periodicity = models.CharField(max_length=20, choices=PERIODICITY)
    start_date = models.DateField(auto_now_add=True)
    next_reset_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # Автоматически рассчитываем дату следующего сброса
        if not self.next_reset_date:
            from datetime import date, timedelta
            if self.periodicity == 'monthly':
                self.next_reset_date = date.today() + timedelta(days=30)
            elif self.periodicity == 'quarterly':
                self.next_reset_date = date.today() + timedelta(days=90)
            elif self.periodicity == 'yearly':
                self.next_reset_date = date.today() + timedelta(days=365)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.name} ({self.get_pocket_type_display()})"


class PocketTransaction(models.Model):
    """Транзакции, связанные с карманами"""
    pocket = models.ForeignKey(Pocket, on_delete=models.CASCADE, related_name='transactions')
    transaction = models.ForeignKey(Transaction, on_delete=models.CASCADE)
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    category = models.CharField(max_length=100)
    transaction_date = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['pocket', 'transaction']


class PocketAlert(models.Model):
    """Оповещения о приближении к лимиту"""
    pocket = models.ForeignKey(Pocket, on_delete=models.CASCADE, related_name='alerts')
    alert_type = models.CharField(max_length=20, choices=[
        ('warning', 'Предупреждение'),
        ('limit_reached', 'Лимит достигнут'),
        ('limit_exceeded', 'Лимит превышен'),
    ])
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']