import math
from apps.mechanics.models import MechanicProfile


def haversine_distance(lat1, lon1, lat2, lon2):
    """Return distance in km between two lat/lon points."""
    R = 6371
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def find_nearby_mechanics(latitude, longitude, radius_km=10, vehicle_type=None):
    """Return list of (MechanicProfile, distance_km) sorted by distance."""
    profiles = MechanicProfile.objects.filter(
        is_available=True,
        is_verified=True,
        current_latitude__isnull=False,
        current_longitude__isnull=False,
    ).select_related('user')

    if vehicle_type and vehicle_type != 'all':
        profiles = profiles.filter(
            vehicle_types_supported__in=[vehicle_type, 'all']
        )

    results = []
    for profile in profiles:
        dist = haversine_distance(
            latitude, longitude,
            profile.current_latitude, profile.current_longitude
        )
        if dist <= radius_km:
            results.append((profile, round(dist, 2)))

    results.sort(key=lambda x: x[1])
    return results
