from django.urls import path
from . import views

app_name = 'mechanics'

urlpatterns = [
    path('mechanic/register/', views.register_mechanic, name='register'),
    path('mechanic/dashboard/', views.mechanic_dashboard, name='dashboard'),
    path('mechanic/profile/', views.mechanic_profile, name='profile'),
    path('mechanic/earnings/', views.mechanic_earnings, name='earnings'),
    path('mechanic/toggle-availability/', views.toggle_availability, name='toggle_availability'),
    path('mechanic/update-location/', views.update_location, name='update_location'),
    path('mechanic/accept-request/<int:pk>/', views.accept_request, name='accept_request'),
    path('mechanic/update-status/<int:pk>/', views.update_job_status, name='update_job_status'),
    path('mechanic/pending-requests/', views.pending_requests_json, name='pending_requests_json'),
]
