from django.contrib import admin
from django.urls import include, path
from main.views import DashboardPageView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('main.urls')),  # Все API маршруты
    path('', DashboardPageView.as_view(), name='dashboard-page'),
]