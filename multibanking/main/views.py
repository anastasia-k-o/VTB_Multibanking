# from django.shortcuts import render, redirect
# from django.views.decorators.csrf import csrf_exempt
# from .services import BankAggregator
#
# # Простые credentials для входа (можно хранить в settings.py)
# ALLOWED_USERS = {
#     'admin': 'password123',
#     'user': 'user123',
# }
#
# def simple_login(request):
#     """Простая аутентификация без БД"""
#     if request.method == 'POST':
#         username = request.POST.get('username')
#         password = request.POST.get('password')
#         team_client_id = request.POST.get('team_client_id')
#         team_client_secret = request.POST.get('team_client_secret')
#
#         # Проверяем credentials
#         if username in ALLOWED_USERS and ALLOWED_USERS[username] == password:
#             # Сохраняем в сессии
#             request.session['user_authenticated'] = True
#             request.session['username'] = username
#             if team_client_id and team_client_secret:
#                 request.session['team_credentials'] = {
#                     'client_id': team_client_id,
#                     'client_secret': team_client_secret
#                 }
#             request.session.modified = True
#             return redirect('dashboard')
#         else:
#             return render(request, 'main/login.html', {'error': 'Неверный логин или пароль'})
#
#     return render(request, 'main/login.html')
#
# def simple_logout(request):
#     """Выход без БД"""
#     request.session.flush()
#     return redirect('login')
#
# def login_required(view_func):
#     """Декоратор для проверки аутентификации без БД"""
#     def wrapper(request, *args, **kwargs):
#         if not request.session.get('user_authenticated'):
#             return redirect('login')
#         return view_func(request, *args, **kwargs)
#     return wrapper
#
# @login_required
# def dashboard(request):
#     """Главная страница"""
#     team_credentials = request.session.get('team_credentials', {})
#     user_bank_credentials = request.session.get('bank_credentials', {})
#
#     if not team_credentials or not user_bank_credentials:
#         return render(request, 'main/setup_credentials.html', {
#             'setup_required': True,
#             'team_credentials_missing': not team_credentials,
#             'bank_credentials_missing': not user_bank_credentials
#         })
#
#     # Создаем агрегатор с TEAM credentials
#     aggregator = BankAggregator(
#         team_client_id=team_credentials['client_id'],
#         team_client_secret=team_credentials['client_secret']
#     )
#
#     # Получаем данные в реальном времени
#     financial_data = aggregator.get_live_financial_overview(user_bank_credentials)
#
#     context = {
#         'sum_balance': f"{financial_data['sum_balance']:,.2f}",
#         'count_accounts': financial_data['count_accounts'],
#         'connected_banks': financial_data['connected_banks'],
#         'accounts': financial_data['accounts'],
#         'errors': financial_data.get('errors', []),
#         'has_data': financial_data['connected_banks'] > 0,
#         'setup_required': False
#     }
#
#     return render(request, 'main/dashboard.html', context)
#
# @login_required
# def setup_credentials(request):
#     """Настройка credentials для банков"""
#     if request.method == 'POST':
#         # Сохраняем BANK credentials
#         credentials = {}
#
#         banks = ['VBank', 'ABank', 'SBank']
#         for bank in banks:
#             username = request.POST.get(f'{bank.lower()}_username')
#             password = request.POST.get(f'{bank.lower()}_password')
#
#             if username and password:
#                 credentials[bank] = {
#                     'username': username,
#                     'password': password,
#                 }
#
#         request.session['bank_credentials'] = credentials
#         request.session.modified = True
#
#         print(f"✅ Сохранены BANK credentials для {len(credentials)} банков")
#         return redirect('dashboard')
#
#     return render(request, 'main/setup_credentials.html')
#
# @login_required
# def clear_credentials(request):
#     """Очистка credentials из сессии"""
#     if 'bank_credentials' in request.session:
#         del request.session['bank_credentials']
#     if 'team_credentials' in request.session:
#         del request.session['team_credentials']
#     print("🗑️ Все credentials очищены")
#     return redirect('dashboard')
from django.http import JsonResponse
from django.shortcuts import render, redirect
from django.views.decorators.csrf import csrf_exempt
from .services import BankAggregator

# Простые credentials для входа
ALLOWED_USERS = {
    'admin': 'password123',
    'user': 'user123',
}


def simple_login(request):
    """Простая аутентификация без БД"""
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        team_client_id = request.POST.get('team_client_id')
        team_client_secret = request.POST.get('team_client_secret')

        print(f"🔐 Попытка входа: {username}")
        print(f"📋 Team ID: {team_client_id}")

        # Проверяем credentials
        if username in ALLOWED_USERS and ALLOWED_USERS[username] == password:
            # Сохраняем в сессии
            request.session['user_authenticated'] = True
            request.session['username'] = username
            if team_client_id and team_client_secret:
                request.session['team_credentials'] = {
                    'client_id': team_client_id,
                    'client_secret': team_client_secret
                }
            request.session.modified = True
            print(f"✅ Успешный вход для пользователя: {username}")
            return redirect('dashboard')
        else:
            print(f"❌ Неверные credentials для: {username}")
            return render(request, 'main/login.html', {'error': 'Неверный логин или пароль'})

    return render(request, 'main/login.html')


def simple_logout(request):
    """Выход без БД"""
    request.session.flush()
    print("🚪 Пользователь вышел из системы")
    return redirect('login')


def login_required(view_func):
    """Декоратор для проверки аутентификации без БД"""

    def wrapper(request, *args, **kwargs):
        if not request.session.get('user_authenticated'):
            return redirect('login')
        return view_func(request, *args, **kwargs)

    return wrapper


@login_required
def dashboard(request):
    """Главная страница"""
    team_credentials = request.session.get('team_credentials', {})
    user_bank_credentials = request.session.get('bank_credentials', {})

    print(
        f"📊 Dashboard: user={request.session.get('username')}, team_creds={bool(team_credentials)}, bank_creds={bool(user_bank_credentials)}")

    if not team_credentials:
        return render(request, 'main/setup_credentials.html', {
            'setup_required': True,
            'team_credentials_missing': True,
            'bank_credentials_missing': not user_bank_credentials
        })

    if not user_bank_credentials:
        return render(request, 'main/setup_credentials.html', {
            'setup_required': True,
            'team_credentials_missing': False,
            'bank_credentials_missing': True
        })

    # Создаем агрегатор с TEAM credentials
    aggregator = BankAggregator(
        team_client_id=team_credentials['client_id'],
        team_client_secret=team_credentials['client_secret']
    )

    # Получаем данные в реальном времени
    print("🔄 Запрашиваем данные из банков...")
    financial_data = aggregator.get_live_financial_overview(user_bank_credentials)

    context = {
        'sum_balance': f"{financial_data['sum_balance']:,.2f}",
        'count_accounts': financial_data['count_accounts'],
        'connected_banks': financial_data['connected_banks'],
        'accounts': financial_data['accounts'],
        'errors': financial_data.get('errors', []),
        'has_data': financial_data['connected_banks'] > 0,
        'setup_required': False
    }

    print(f"✅ Данные получены: {financial_data['connected_banks']} банков, {financial_data['count_accounts']} счетов")
    return render(request, 'main/dashboard.html', context)


@login_required
def setup_credentials(request):
    """Настройка credentials для банков"""
    if request.method == 'POST':
        # Сохраняем BANK credentials
        credentials = {}

        banks = ['VBank', 'ABank', 'SBank']
        for bank in banks:
            username = request.POST.get(f'{bank.lower()}_username')
            password = request.POST.get(f'{bank.lower()}_password')

            if username and password:
                credentials[bank] = {
                    'username': username,
                    'password': password,
                }
                print(f"✅ Добавлены credentials для {bank}: {username}")

        request.session['bank_credentials'] = credentials
        request.session.modified = True

        print(f"💾 Сохранены BANK credentials для {len(credentials)} банков")
        return redirect('dashboard')

    return render(request, 'main/setup_credentials.html')


@login_required
def clear_credentials(request):
    """Очистка credentials из сессии"""
    if 'bank_credentials' in request.session:
        del request.session['bank_credentials']
        print("🗑️ BANK credentials очищены")
    if 'team_credentials' in request.session:
        del request.session['team_credentials']
        print("🗑️ TEAM credentials очищены")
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