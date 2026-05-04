from django.urls import path
from . import views

app_name = 'bookings'

urlpatterns = [
    path('request-service/', views.request_service, name='request_service'),
    path('booking/<int:pk>/', views.booking_detail, name='booking_detail'),
    path('booking/<int:pk>/status/', views.booking_status_json, name='booking_status_json'),
    path('booking/<int:pk>/cancel/', views.cancel_request, name='cancel_request'),
    path('booking/<int:pk>/set-price/', views.set_price, name='set_price'),
    path('mechanics/nearby/', views.nearby_mechanics, name='nearby_mechanics'),
]
