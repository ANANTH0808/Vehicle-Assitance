from django.urls import path
from . import views

app_name = 'payments'

urlpatterns = [
    path('payment/<int:pk>/', views.initiate_payment, name='initiate'),
    path('payment/verify/', views.verify_payment, name='verify'),
    path('payment/<int:pk>/cash/', views.cash_payment, name='cash'),
]
