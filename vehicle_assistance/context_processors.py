from django.conf import settings


def global_settings(request):
    return {
        'GOOGLE_MAPS_API_KEY': settings.GOOGLE_MAPS_API_KEY,
        'RAZORPAY_KEY_ID': settings.RAZORPAY_KEY_ID,
    }
