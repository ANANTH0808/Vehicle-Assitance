from django.contrib import admin
from .models import ServiceRequest, Review


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'customer', 'mechanic', 'vehicle_type', 'issue_type',
        'status', 'price', 'is_paid', 'created_at'
    )
    list_filter = ('status', 'vehicle_type', 'issue_type', 'is_paid')
    search_fields = ('customer__name', 'customer__email', 'mechanic__name')
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'updated_at')
    raw_id_fields = ('customer', 'mechanic')

    fieldsets = (
        ('Request Info', {'fields': ('customer', 'mechanic', 'vehicle_type', 'issue_type', 'description', 'issue_image')}),
        ('Location', {'fields': ('user_latitude', 'user_longitude', 'user_address', 'mechanic_latitude', 'mechanic_longitude')}),
        ('Status & Payment', {'fields': ('status', 'price', 'is_paid', 'cancel_reason')}),
        ('Timestamps', {'fields': ('created_at', 'updated_at')}),
    )


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('customer', 'mechanic', 'rating', 'created_at')
    list_filter = ('rating',)
    search_fields = ('customer__name', 'mechanic__name')
    readonly_fields = ('created_at',)
