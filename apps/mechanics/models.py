from django.db import models
from django.conf import settings


class MechanicProfile(models.Model):
    VEHICLE_TYPES = [
        ('two_wheeler', 'Two Wheeler'),
        ('four_wheeler', 'Four Wheeler'),
        ('heavy', 'Heavy Vehicle'),
        ('all', 'All Types'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='mechanic_profile'
    )
    bio = models.TextField(blank=True)
    experience_years = models.PositiveIntegerField(default=0)
    vehicle_types_supported = models.CharField(
        max_length=20, choices=VEHICLE_TYPES, default='all'
    )
    is_verified = models.BooleanField(default=False)
    is_available = models.BooleanField(default=False)
    current_latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    current_longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    rating = models.DecimalField(max_digits=3, decimal_places=2, default=0.00)
    total_jobs = models.PositiveIntegerField(default=0)
    total_earnings = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)

    # Verification documents
    id_proof = models.FileField(upload_to='mechanic_docs/', blank=True, null=True)
    certificate = models.FileField(upload_to='mechanic_docs/', blank=True, null=True)
    workshop_image = models.ImageField(upload_to='mechanic_docs/', blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Mechanic Profile'
        verbose_name_plural = 'Mechanic Profiles'

    def __str__(self):
        return f'{self.user.name} - Mechanic'

    def update_rating(self):
        from apps.bookings.models import Review
        reviews = Review.objects.filter(mechanic=self.user)
        if reviews.exists():
            avg = reviews.aggregate(models.Avg('rating'))['rating__avg']
            self.rating = round(avg, 2)
            self.save(update_fields=['rating'])
