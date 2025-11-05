from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.conf import settings
from .services.live_aggregator import LiveBankAggregator

@login_required
def dashboard(request):
    """Главная страница - данные запрашиваются в реальном времени"""
    
    # Получаем credentials из сессии или формы
    user_credentials = request.session.get('bank_credentials', {})
    
    if not user_credentials:
        # Если credentials нет, показываем форму ввода
        return render(request, 'front/setup_credentials.html')
    
    # Создаем агрегатор с credentials команды
    aggregator = LiveBankAggregator(
        team_client_id=settings.TEAM_CLIENT_ID,
        team_client_secret=settings.TEAM_CLIENT_SECRET
    )
    
    # Получаем данные в реальном времени
    financial_data = aggregator.get_live_financial_overview(user_credentials)
    
    context = {
        'total_balance': f"{financial_data['total_balance']:,.2f}",
        'total_accounts': financial_data['total_accounts'],
        'connected_banks': financial_data['connected_banks'],
        'accounts': financial_data['accounts'],
        'has_data': financial_data['connected_banks'] > 0
    }
    
    return render(request, 'front/dashboard.html', context)

@login_required
def setup_credentials(request):
    """Настройка credentials для банков (не сохраняем в БД)"""
    if request.method == 'POST':
        # Сохраняем credentials в сессии (временное хранение)
        credentials = {
            'VBank': {
                'username': request.POST.get('vbank_username'),
                'password': request.POST.get('vbank_password'),
                'client_id': request.POST.get('vbank_client_id'),
            },
            'ABank': {
                'username': request.POST.get('abank_username'),
                'password': request.POST.get('abank_password'),
                'client_id': request.POST.get('abank_client_id'),
            },
            'SBank': {
                'username': request.POST.get('sbank_username'),
                'password': request.POST.get('sbank_password'),
                'client_id': request.POST.get('sbank_client_id'),
            }
        }
        
        # Сохраняем в сессии (временное хранение на время сессии)
        request.session['bank_credentials'] = credentials
        request.session.modified = True
        
        return redirect('dashboard')
    
    return render(request, 'front/setup_credentials.html')

@login_required
def clear_credentials(request):
    """Очистка credentials из сессии"""
    if 'bank_credentials' in request.session:
        del request.session['bank_credentials']
    return redirect('dashboard')

@login_required
def refresh_data(request):
    """Принудительное обновление данных"""
    # Просто редирект на dashboard - данные всегда свежие
    return redirect('dashboard')

@login_required
def api_financial_data(request):
    """API endpoint для фронтенда"""
    user_credentials = request.session.get('bank_credentials', {})
    
    if not user_credentials:
        return JsonResponse({'error': 'Credentials not set'}, status=400)
    
    aggregator = LiveBankAggregator(
        team_client_id=settings.TEAM_CLIENT_ID,
        team_client_secret=settings.TEAM_CLIENT_SECRET
    )
    
    financial_data = aggregator.get_live_financial_overview(user_credentials)
    
    return JsonResponse(financial_data)