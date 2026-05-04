import json
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone

from .forms import MechanicRegistrationForm, MechanicProfileUpdateForm
from .models import MechanicProfile
from apps.bookings.models import ServiceRequest


def register_mechanic(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    if request.method == 'POST':
        form = MechanicRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            profile = form.save()
            login(request, profile.user)
            messages.success(request, 'Registration submitted! Await admin verification.')
            return redirect('mechanics:dashboard')
    else:
        form = MechanicRegistrationForm()
    return render(request, 'mechanics/register.html', {'form': form})


@login_required
def mechanic_dashboard(request):
    if not request.user.is_mechanic:
        return redirect('accounts:dashboard')

    profile = get_object_or_404(MechanicProfile, user=request.user)

    pending_requests = ServiceRequest.objects.filter(
        status='requested',
        mechanic__isnull=True,
    ).order_by('-created_at')[:10]

    my_active = ServiceRequest.objects.filter(
        mechanic=request.user,
        status__in=['accepted', 'on_the_way', 'arrived', 'in_progress']
    ).first()

    recent_jobs = ServiceRequest.objects.filter(
        mechanic=request.user,
        status='completed'
    ).order_by('-created_at')[:5]

    return render(request, 'mechanics/dashboard.html', {
        'profile': profile,
        'pending_requests': pending_requests,
        'active_job': my_active,
        'recent_jobs': recent_jobs,
    })


@login_required
@require_POST
def toggle_availability(request):
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    profile = get_object_or_404(MechanicProfile, user=request.user)

    try:
        data = json.loads(request.body)
        lat = data.get('latitude')
        lng = data.get('longitude')
    except (json.JSONDecodeError, AttributeError):
        lat = lng = None

    profile.is_available = not profile.is_available
    if profile.is_available and lat and lng:
        profile.current_latitude = lat
        profile.current_longitude = lng
    elif not profile.is_available:
        profile.current_latitude = None
        profile.current_longitude = None

    profile.save()
    return JsonResponse({
        'is_available': profile.is_available,
        'message': 'You are now online.' if profile.is_available else 'You are now offline.',
    })


@login_required
@require_POST
def update_location(request):
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    try:
        data = json.loads(request.body)
        lat = float(data['latitude'])
        lng = float(data['longitude'])
    except (json.JSONDecodeError, KeyError, ValueError):
        return JsonResponse({'error': 'Invalid location data'}, status=400)

    profile = get_object_or_404(MechanicProfile, user=request.user)
    profile.current_latitude = lat
    profile.current_longitude = lng
    profile.save(update_fields=['current_latitude', 'current_longitude'])
    return JsonResponse({'status': 'ok'})


@login_required
@require_POST
def accept_request(request, pk):
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    profile = get_object_or_404(MechanicProfile, user=request.user)
    if not profile.is_verified:
        return JsonResponse({'error': 'Account not verified yet.'}, status=403)

    service_request = get_object_or_404(ServiceRequest, pk=pk, status='requested', mechanic__isnull=True)

    # Ensure mechanic has no other active job
    active = ServiceRequest.objects.filter(
        mechanic=request.user,
        status__in=['accepted', 'on_the_way', 'arrived', 'in_progress']
    ).exists()
    if active:
        return JsonResponse({'error': 'You already have an active job.'}, status=400)

    service_request.mechanic = request.user
    service_request.status = 'accepted'
    service_request.mechanic_latitude = profile.current_latitude
    service_request.mechanic_longitude = profile.current_longitude
    service_request.save()

    return JsonResponse({
        'status': 'accepted',
        'request_id': service_request.id,
        'customer_name': service_request.customer.name,
        'customer_phone': service_request.customer.phone,
        'redirect': f'/booking/{service_request.id}/',
    })


@login_required
@require_POST
def update_job_status(request, pk):
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    service_request = get_object_or_404(ServiceRequest, pk=pk, mechanic=request.user)

    try:
        data = json.loads(request.body)
        new_status = data.get('status')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'Invalid data'}, status=400)

    valid_transitions = {
        'accepted': 'on_the_way',
        'on_the_way': 'arrived',
        'arrived': 'in_progress',
        'in_progress': 'completed',
    }

    if new_status != valid_transitions.get(service_request.status):
        return JsonResponse({'error': 'Invalid status transition.'}, status=400)

    service_request.status = new_status

    if new_status == 'completed':
        profile = MechanicProfile.objects.get(user=request.user)
        profile.total_jobs += 1
        if service_request.price:
            profile.total_earnings += service_request.price
        profile.save(update_fields=['total_jobs', 'total_earnings'])

    service_request.save()
    return JsonResponse({'status': new_status, 'label': service_request.get_status_display()})


@login_required
def mechanic_profile(request):
    if not request.user.is_mechanic:
        return redirect('accounts:dashboard')

    profile = get_object_or_404(MechanicProfile, user=request.user)

    if request.method == 'POST':
        form = MechanicProfileUpdateForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('mechanics:profile')
    else:
        form = MechanicProfileUpdateForm(instance=profile)

    return render(request, 'mechanics/profile.html', {'form': form, 'profile': profile})


@login_required
def mechanic_earnings(request):
    if not request.user.is_mechanic:
        return redirect('accounts:dashboard')

    profile = get_object_or_404(MechanicProfile, user=request.user)
    completed_jobs = ServiceRequest.objects.filter(
        mechanic=request.user, status='completed'
    ).order_by('-created_at')

    return render(request, 'mechanics/earnings.html', {
        'profile': profile,
        'jobs': completed_jobs,
    })


def pending_requests_json(request):
    """AJAX endpoint for mechanic dashboard polling."""
    if not request.user.is_authenticated or not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    requests_qs = ServiceRequest.objects.filter(
        status='requested',
        mechanic__isnull=True,
    ).order_by('-created_at')[:10]

    data = [{
        'id': r.id,
        'issue_type': r.get_issue_type_display(),
        'vehicle_type': r.get_vehicle_type_display(),
        'description': r.description[:100],
        'latitude': float(r.user_latitude) if r.user_latitude else None,
        'longitude': float(r.user_longitude) if r.user_longitude else None,
        'created_at': r.created_at.strftime('%d %b %Y %H:%M'),
    } for r in requests_qs]

    return JsonResponse({'requests': data})
