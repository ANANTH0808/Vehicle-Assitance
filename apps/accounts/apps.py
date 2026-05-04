from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.accounts'
    label = 'accounts'

    def ready(self):
        from django.contrib import admin
        admin.site.site_header = "RescueRide Administration"
        admin.site.site_title = "RescueRide Admin"
        admin.site.index_title = "Welcome to RescueRide Admin Panel"
