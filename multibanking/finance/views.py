from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from datetime import datetime, timedelta
import base64
from io import BytesIO
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from .services import BankAggregator

@login_required
def finance_dashboard(request):
    """Главная страница с финансовыми графиками для всех банков"""
    
    # Получаем учетные данные пользователя для всех банков
    user_credentials = get_user_credentials(request.user)
    
    # Создаем агрегатор
    aggregator = BankAggregator(
        team_client_id=settings.TEAM_CLIENT_ID,
        team_client_secret=settings.TEAM_CLIENT_SECRET
    )
    
    # Получаем данные за последние 30 дней
    end_date = datetime.now()
    start_date = end_date - timedelta(days=30)
    
    transactions_data = aggregator.get_transactions_history(
        user_bank_credentials=user_credentials,
        from_date=start_date,
        to_date=end_date,
        get_all_pages=True
    )
    
    # Генерируем графики
    charts_context = generate_daily_charts(transactions_data)
    
    context = {
        'transactions_data': transactions_data,
        'period': f"{start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}",
        'bank_status': transactions_data.get('bank_status', {}),
        **charts_context
    }
    
    return render(request, 'finance/dashboard.html', context)

def generate_daily_charts(transactions_data):
    """Генерация графиков доходов и расходов по дням для всех банков"""
    daily_data = transactions_data.get('daily_data', {})
    
    if not daily_data:
        return {
            'income_chart': None,
            'expense_chart': None,
            'combined_chart': None
        }
    
    # Сортируем данные по дате
    sorted_dates = sorted(daily_data.keys())
    
    # Фильтруем даты, которые можно преобразовать
    valid_dates = []
    incomes = []
    expenses = []
    
    for date_str in sorted_dates:
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%d')
            valid_dates.append(date_obj)
            incomes.append(daily_data[date_str]['income'])
            expenses.append(daily_data[date_str]['expense'])
        except ValueError:
            continue  # Пропускаем некорректные даты
    
    if not valid_dates:
        return {
            'income_chart': None,
            'expense_chart': None,
            'combined_chart': None
        }
    
    # Создаем отдельные графики
    income_chart = create_income_chart(valid_dates, incomes)
    expense_chart = create_expense_chart(valid_dates, expenses)
    combined_chart = create_combined_chart(valid_dates, incomes, expenses)
    
    return {
        'income_chart': income_chart,
        'expense_chart': expense_chart,
        'combined_chart': combined_chart
    }

def create_income_chart(dates, incomes):
    """Создание графика доходов по дням"""
    try:
        plt.figure(figsize=(10, 6))
        
        # График доходов
        plt.plot(dates, incomes, color='#2ecc71', linewidth=3, marker='o', markersize=6)
        plt.fill_between(dates, incomes, alpha=0.3, color='#2ecc71')
        
        # Настройка внешнего вида
        plt.title('Доходы по дням', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Дата', fontsize=12)
        plt.ylabel('Сумма (руб)', fontsize=12)
        plt.grid(True, alpha=0.3)
        
        # Форматирование дат на оси X
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%d.%m'))
        plt.gca().xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        plt.xticks(rotation=45)
        
        # Добавляем подписи значений для значительных сумм
        for i, (date, income) in enumerate(zip(dates, incomes)):
            if income > max(incomes) * 0.1:  # Только для значений > 10% от максимума
                plt.annotate(f'{income:,.0f}', 
                           (date, income),
                           textcoords="offset points", 
                           xytext=(0,10), 
                           ha='center',
                           fontsize=9,
                           color='#27ae60')
        
        plt.tight_layout()
        
        # Конвертируем в base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
        
    except Exception as e:
        print(f"Error creating income chart: {e}")
        return None

def create_expense_chart(dates, expenses):
    """Создание графика расходов по дням"""
    try:
        plt.figure(figsize=(10, 6))
        
        # График расходов
        plt.plot(dates, expenses, color='#e74c3c', linewidth=3, marker='o', markersize=6)
        plt.fill_between(dates, expenses, alpha=0.3, color='#e74c3c')
        
        # Настройка внешнего вида
        plt.title('Расходы по дням', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Дата', fontsize=12)
        plt.ylabel('Сумма (руб)', fontsize=12)
        plt.grid(True, alpha=0.3)
        
        # Форматирование дат на оси X
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%d.%m'))
        plt.gca().xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        plt.xticks(rotation=45)
        
        # Добавляем подписи значений для значительных сумм
        for i, (date, expense) in enumerate(zip(dates, expenses)):
            if expense > max(expenses) * 0.1:  # Только для значений > 10% от максимума
                plt.annotate(f'{expense:,.0f}', 
                           (date, expense),
                           textcoords="offset points", 
                           xytext=(0,10), 
                           ha='center',
                           fontsize=9,
                           color='#c0392b')
        
        plt.tight_layout()
        
        # Конвертируем в base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
        
    except Exception as e:
        print(f"Error creating expense chart: {e}")
        return None

def create_combined_chart(dates, incomes, expenses):
    """Создание комбинированного графика доходов и расходов"""
    try:
        plt.figure(figsize=(12, 6))
        
        # Графики доходов и расходов
        plt.plot(dates, incomes, color='#2ecc71', linewidth=2, marker='o', markersize=4, label='Доходы')
        plt.plot(dates, expenses, color='#e74c3c', linewidth=2, marker='o', markersize=4, label='Расходы')
        
        # Заполнение между графиками
        plt.fill_between(dates, incomes, expenses, where=(incomes > expenses), 
                        alpha=0.3, color='#2ecc71', label='Положительный баланс')
        plt.fill_between(dates, incomes, expenses, where=(incomes <= expenses), 
                        alpha=0.3, color='#e74c3c', label='Отрицательный баланс')
        
        # Настройка внешнего вида
        plt.title('Доходы и расходы по дням', fontsize=16, fontweight='bold', pad=20)
        plt.xlabel('Дата', fontsize=12)
        plt.ylabel('Сумма (руб)', fontsize=12)
        plt.legend()
        plt.grid(True, alpha=0.3)
        
        # Форматирование дат на оси X
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%d.%m'))
        plt.gca().xaxis.set_major_locator(mdates.WeekdayLocator(interval=1))
        plt.xticks(rotation=45)
        
        plt.tight_layout()
        
        # Конвертируем в base64
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        buffer.seek(0)
        image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
        plt.close()
        
        return f"data:image/png;base64,{image_base64}"
        
    except Exception as e:
        print(f"Error creating combined chart: {e}")
        return None

def get_user_credentials(user):
    """Получение учетных данных пользователя для всех банков"""
    # Замените на вашу логику получения учетных данных
    return {
        'VBank': {
            'username': getattr(user, 'vbank_username', ''),
            'password': getattr(user, 'vbank_password', ''),
            'client_id': getattr(user, 'vbank_client_id', '')
        },
        'ABank': {
            'username': getattr(user, 'abank_username', ''),
            'password': getattr(user, 'abank_password', ''),
            'client_id': getattr(user, 'abank_client_id', '')
        },
        'SBank': {
            'username': getattr(user, 'sbank_username', ''),
            'password': getattr(user, 'sbank_password', ''),
            'client_id': getattr(user, 'sbank_client_id', '')
        }
    }