import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.conf import settings

from .models import ServiceRequest, Review
from .forms import ServiceRequestForm, ReviewForm, CancelRequestForm
from .utils import find_nearby_mechanics


@login_required
def request_service(request):
    if request.user.is_mechanic:
        return redirect('mechanics:dashboard')

    # Block duplicate active requests
    active = ServiceRequest.objects.filter(
        customer=request.user,
        status__in=['requested', 'accepted', 'on_the_way', 'arrived', 'in_progress']
    ).first()
    if active:
        messages.warning(request, 'You already have an active service request.')
        return redirect('bookings:booking_detail', pk=active.pk)

    if request.method == 'POST':
        form = ServiceRequestForm(request.POST, request.FILES)
        if form.is_valid():
            lat = form.cleaned_data.get('user_latitude')
            lng = form.cleaned_data.get('user_longitude')
            address = form.cleaned_data.get('user_address', '').strip()

            if not lat and not address:
                form.add_error('user_address', 'Please allow location access or enter your address manually.')
            else:
                service_request = form.save(commit=False)
                service_request.customer = request.user
                # Fallback coordinates (0,0) when GPS unavailable — mechanic sees address instead
                service_request.user_latitude = lat or None
                service_request.user_longitude = lng or None
                service_request.save()
                messages.success(request, 'Service request submitted! Finding mechanics...')
                return redirect('bookings:booking_detail', pk=service_request.pk)
    else:
        form = ServiceRequestForm()

    return render(request, 'bookings/request_service.html', {'form': form})


@login_required
def booking_detail(request, pk):
    if request.user.is_mechanic:
        service_request = get_object_or_404(ServiceRequest, pk=pk, mechanic=request.user)
    else:
        service_request = get_object_or_404(ServiceRequest, pk=pk, customer=request.user)

    review = None
    review_form = None
    if service_request.status == 'completed':
        try:
            review = service_request.review
        except Review.DoesNotExist:
            if not request.user.is_mechanic:
                review_form = ReviewForm()

    if request.method == 'POST' and 'submit_review' in request.POST:
        # Guard: if already reviewed, silently redirect (idempotent)
        try:
            service_request.review
            return redirect('bookings:booking_detail', pk=pk)
        except Review.DoesNotExist:
            pass
        review_form = ReviewForm(request.POST)
        if review_form.is_valid() and service_request.mechanic:
            rev = review_form.save(commit=False)
            rev.service_request = service_request
            rev.customer = request.user
            rev.mechanic = service_request.mechanic
            rev.save()
            messages.success(request, 'Thank you for your review!')
            return redirect('bookings:booking_detail', pk=pk)

    STATUS_STEPS = [
        ('requested', 'Requested'),
        ('accepted', 'Accepted'),
        ('on_the_way', 'On Way'),
        ('arrived', 'Arrived'),
        ('in_progress', 'Repairing'),
        ('completed', 'Done'),
    ]
    status_keys = [s[0] for s in STATUS_STEPS]
    try:
        status_index = status_keys.index(service_request.status) + 1
    except ValueError:
        status_index = 0

    return render(request, 'bookings/booking_detail.html', {
        'service_request': service_request,
        'review': review,
        'review_form': review_form,
        'GOOGLE_MAPS_API_KEY': settings.GOOGLE_MAPS_API_KEY,
        'status_steps': STATUS_STEPS,
        'status_index': status_index,
    })


@login_required
def booking_status_json(request, pk):
    """Polling endpoint for live status updates."""
    if request.user.is_mechanic:
        sr = get_object_or_404(ServiceRequest, pk=pk, mechanic=request.user)
    else:
        sr = get_object_or_404(ServiceRequest, pk=pk, customer=request.user)

    mechanic_data = None
    if sr.mechanic:
        try:
            mp = sr.mechanic.mechanic_profile
            mechanic_data = {
                'name': sr.mechanic.name,
                'phone': sr.mechanic.phone,
                'rating': float(mp.rating),
                'latitude': float(mp.current_latitude) if mp.current_latitude else None,
                'longitude': float(mp.current_longitude) if mp.current_longitude else None,
                'vehicle_types': mp.get_vehicle_types_supported_display(),
            }
        except Exception:
            pass

    return JsonResponse({
        'status': sr.status,
        'status_label': sr.get_status_display(),
        'status_color': sr.status_color,
        'mechanic': mechanic_data,
        'price': float(sr.price) if sr.price else None,
        'is_paid': sr.is_paid,
    })


@login_required
def nearby_mechanics(request):
    """AJAX: return nearby available mechanics as JSON."""
    lat = request.GET.get('lat')
    lng = request.GET.get('lng')
    vehicle_type = request.GET.get('vehicle_type', 'all')
    radius = float(request.GET.get('radius', settings.MECHANIC_SEARCH_RADIUS_KM))

    if not lat or not lng:
        return JsonResponse({'error': 'Location required'}, status=400)

    try:
        lat, lng = float(lat), float(lng)
    except ValueError:
        return JsonResponse({'error': 'Invalid location'}, status=400)

    mechanics_list = find_nearby_mechanics(lat, lng, radius_km=radius, vehicle_type=vehicle_type)

    data = [{
        'id': profile.user_id,
        'name': profile.user.name,
        'rating': float(profile.rating),
        'total_jobs': profile.total_jobs,
        'vehicle_types': profile.get_vehicle_types_supported_display(),
        'experience': profile.experience_years,
        'distance_km': dist,
        'latitude': float(profile.current_latitude),
        'longitude': float(profile.current_longitude),
    } for profile, dist in mechanics_list]

    return JsonResponse({'mechanics': data, 'count': len(data)})


@login_required
@require_POST
def cancel_request(request, pk):
    service_request = get_object_or_404(ServiceRequest, pk=pk, customer=request.user)

    if not service_request.can_cancel:
        return JsonResponse({'error': 'Cannot cancel at this stage.'}, status=400)

    try:
        data = json.loads(request.body)
        reason = data.get('reason', '')
    except json.JSONDecodeError:
        reason = ''

    service_request.status = 'cancelled'
    service_request.cancel_reason = reason
    service_request.save()

    return JsonResponse({'status': 'cancelled', 'message': 'Request cancelled successfully.'})


@login_required
@require_POST
def set_price(request, pk):
    """Mechanic sets the price for a job."""
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    service_request = get_object_or_404(ServiceRequest, pk=pk, mechanic=request.user)

    try:
        data = json.loads(request.body)
        price = float(data['price'])
        if price <= 0:
            raise ValueError
    except (json.JSONDecodeError, KeyError, ValueError):
        return JsonResponse({'error': 'Invalid price'}, status=400)

    service_request.price = price
    service_request.save(update_fields=['price'])
    return JsonResponse({'price': price, 'message': 'Price set successfully.'})
