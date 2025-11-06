from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.conf import settings
from .services import BankAggregator


@login_required
def dashboard(request):
    """Главная страница - данные запрашиваются в реальном времени"""

    # Получаем credentials из сессии
    team_credentials = request.session.get('team_credentials', {})
    user_bank_credentials = request.session.get('bank_credentials', {})

    if not team_credentials or not user_bank_credentials:
        # Если нет credentials, показываем форму ввода
        return render(request, 'front/setup_credentials.html', {
            'setup_required': True,
            'team_credentials_missing': not team_credentials,
            'bank_credentials_missing': not user_bank_credentials
        })

    # Создаем агрегатор с TEAM credentials из сессии
    aggregator = BankAggregator(
        team_client_id=team_credentials['client_id'],
        team_client_secret=team_credentials['client_secret']
    )

    # Получаем данные в реальном времени
    financial_data = aggregator.get_live_financial_overview(user_bank_credentials)

    context = {
        'sum_balance': f"{financial_data['sum_balance']:,.2f}",
        'count_accounts': financial_data['count_accounts'],
        'connected_banks': financial_data['connected_banks'],
        'accounts': financial_data['accounts'],
        'has_data': financial_data['connected_banks'] > 0,
        'setup_required': False
    }

    return render(request, 'front/dashboard.html', context)


@login_required
def setup_credentials(request):
    """Настройка credentials для команды и банков"""
    if request.method == 'POST':
        # 1. Сохраняем TEAM credentials
        team_client_id = request.POST.get('team_client_id')
        team_client_secret = request.POST.get('team_client_secret')

        if team_client_id and team_client_secret:
            request.session['team_credentials'] = {
                'client_id': team_client_id,
                'client_secret': team_client_secret
            }

        # 2. Сохраняем BANK credentials
        credentials = {}

        banks = ['VBank', 'ABank', 'SBank']
        for bank in banks:
            username = request.POST.get(f'{bank.lower()}_username')
            password = request.POST.get(f'{bank.lower()}_password')
            client_id = request.POST.get(f'{bank.lower()}_client_id')

            if username and password:
                credentials[bank] = {
                    'username': username,
                    'password': password,
                    'client_id': client_id or f"user_{username}"
                }

        request.session['bank_credentials'] = credentials
        request.session.modified = True

        print(f"✅ Сохранены TEAM credentials и BANK credentials для {len(credentials)} банков")
        return redirect('dashboard')

    return render(request, 'front/setup_credentials.html')


@login_required
def clear_credentials(request):
    """Очистка всех credentials из сессии"""
    if 'team_credentials' in request.session:
        del request.session['team_credentials']
    if 'bank_credentials' in request.session:
        del request.session['bank_credentials']
    print("🗑️ Все credentials очищены")
    return redirect('dashboard')


@login_required
def api_financial_data(request):
    """API endpoint для фронтенда"""
    team_credentials = request.session.get('team_credentials', {})
    user_bank_credentials = request.session.get('bank_credentials', {})

    if not team_credentials or not user_bank_credentials:
        return JsonResponse({'error': 'Credentials not set'}, status=400)

    aggregator = BankAggregator(
        team_client_id=team_credentials['client_id'],
        team_client_secret=team_credentials['client_secret']
    )

    financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
    return JsonResponse(financial_data)