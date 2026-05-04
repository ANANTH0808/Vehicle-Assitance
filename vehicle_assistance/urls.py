from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.accounts.urls', namespace='accounts')),
    path('', include('apps.mechanics.urls', namespace='mechanics')),
    path('', include('apps.bookings.urls', namespace='bookings')),
    path('', include('apps.payments.urls', namespace='payments')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = 'vehicle_assistance.views.handler404'
handler500 = 'vehicle_assistance.views.handler500'
