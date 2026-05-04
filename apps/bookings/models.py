from django.db import models
from django.conf import settings


class ServiceRequest(models.Model):
    class Status(models.TextChoices):
        REQUESTED = 'requested', 'Requested'
        ACCEPTED = 'accepted', 'Accepted'
        ON_THE_WAY = 'on_the_way', 'On The Way'
        ARRIVED = 'arrived', 'Arrived'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    class IssueType(models.TextChoices):
        FLAT_TYRE = 'flat_tyre', 'Flat Tyre'
        ENGINE_FAILURE = 'engine_failure', 'Engine Failure'
        BATTERY_DEAD = 'battery_dead', 'Battery Dead'
        FUEL_EMPTY = 'fuel_empty', 'Fuel Empty'
        BRAKE_ISSUE = 'brake_issue', 'Brake Issue'
        OVERHEATING = 'overheating', 'Overheating'
        ACCIDENT = 'accident', 'Accident Damage'
        ELECTRICAL = 'electrical', 'Electrical Issue'
        OTHER = 'other', 'Other'

    class VehicleType(models.TextChoices):
        TWO_WHEELER = 'two_wheeler', 'Two Wheeler'
        FOUR_WHEELER = 'four_wheeler', 'Four Wheeler'
        HEAVY = 'heavy', 'Heavy Vehicle'

    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='service_requests_as_customer'
    )
    mechanic = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='service_requests_as_mechanic'
    )
    vehicle_type = models.CharField(max_length=20, choices=VehicleType.choices)
    issue_type = models.CharField(max_length=30, choices=IssueType.choices)
    description = models.TextField(blank=True)
    issue_image = models.ImageField(upload_to='issue_images/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)

    user_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    user_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    user_address = models.CharField(max_length=500, blank=True)

    mechanic_latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    mechanic_longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    is_paid = models.BooleanField(default=False)

    cancel_reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Service Request'
        verbose_name_plural = 'Service Requests'
        ordering = ['-created_at']

    def __str__(self):
        return f'#{self.id} - {self.customer.name} - {self.get_issue_type_display()}'

    @property
    def status_color(self):
        colors = {
            'requested': 'yellow',
            'accepted': 'blue',
            'on_the_way': 'indigo',
            'arrived': 'purple',
            'in_progress': 'orange',
            'completed': 'green',
            'cancelled': 'red',
        }
        return colors.get(self.status, 'gray')

    @property
    def can_cancel(self):
        return self.status in ['requested', 'accepted']


class Review(models.Model):
    service_request = models.OneToOneField(
        ServiceRequest, on_delete=models.CASCADE, related_name='review'
    )
    customer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews_given'
    )
    mechanic = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='reviews_received'
    )
    rating = models.PositiveSmallIntegerField(
        choices=[(i, i) for i in range(1, 6)]
    )
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Review'
        verbose_name_plural = 'Reviews'

    def __str__(self):
        return f'Review for {self.mechanic.name} by {self.customer.name} - {self.rating}★'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Update mechanic's average rating
        try:
            self.mechanic.mechanic_profile.update_rating()
        except Exception:
            pass
