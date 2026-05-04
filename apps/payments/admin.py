from django.contrib import admin
from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('id', 'service_request', 'amount', 'method', 'status', 'created_at')
    list_filter = ('status', 'method')
    search_fields = ('service_request__customer__name', 'razorpay_payment_id')
    readonly_fields = ('created_at', 'updated_at', 'razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature')
