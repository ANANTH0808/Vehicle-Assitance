from django.contrib import admin
from django.utils.html import format_html
from .models import MechanicProfile


@admin.register(MechanicProfile)
class MechanicProfileAdmin(admin.ModelAdmin):
    list_display = (
        'user', 'vehicle_types_supported', 'is_verified', 'is_available',
        'rating', 'total_jobs', 'total_earnings', 'created_at'
    )
    list_filter = ('is_verified', 'is_available', 'vehicle_types_supported')
    search_fields = ('user__name', 'user__email', 'user__phone')
    actions = ['verify_mechanics', 'unverify_mechanics']
    readonly_fields = ('rating', 'total_jobs', 'total_earnings', 'created_at', 'updated_at')

    def verify_mechanics(self, request, queryset):
        queryset.update(is_verified=True)
        self.message_user(request, f'{queryset.count()} mechanic(s) verified.')
    verify_mechanics.short_description = 'Verify selected mechanics'

    def unverify_mechanics(self, request, queryset):
        queryset.update(is_verified=False)
        self.message_user(request, f'{queryset.count()} mechanic(s) unverified.')
    unverify_mechanics.short_description = 'Unverify selected mechanics'

    def doc_preview(self, obj):
        if obj.id_proof:
            return format_html('<a href="{}" target="_blank">View ID Proof</a>', obj.id_proof.url)
        return 'No document'
    doc_preview.short_description = 'ID Proof'
