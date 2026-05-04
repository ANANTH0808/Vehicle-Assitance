from django.shortcuts import render, redirect
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST

from .forms import CustomerRegistrationForm, LoginForm, ProfileUpdateForm
from apps.bookings.models import ServiceRequest


def home(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    return render(request, 'home.html')


def register_customer(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    if request.method == 'POST':
        form = CustomerRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f'Welcome, {user.name}! Your account has been created.')
            return redirect('accounts:dashboard')
    else:
        form = CustomerRegistrationForm()
    return render(request, 'accounts/register.html', {'form': form, 'role': 'customer'})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('accounts:dashboard')
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.name}!')
            next_url = request.GET.get('next', 'accounts:dashboard')
            return redirect(next_url)
        else:
            messages.error(request, 'Invalid email or password.')
    else:
        form = LoginForm()
    return render(request, 'accounts/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('accounts:login')


@login_required
def dashboard(request):
    user = request.user
    if user.is_mechanic:
        return redirect('mechanics:dashboard')
    if user.is_admin_user or user.is_staff:
        return redirect('/admin/')

    # Customer dashboard
    recent_requests = ServiceRequest.objects.filter(
        customer=user
    ).select_related('mechanic').order_by('-created_at')[:5]

    active_request = ServiceRequest.objects.filter(
        customer=user,
        status__in=['requested', 'accepted', 'on_the_way', 'arrived', 'in_progress']
    ).first()

    return render(request, 'users/dashboard.html', {
        'recent_requests': recent_requests,
        'active_request': active_request,
    })


@login_required
def profile(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
    else:
        form = ProfileUpdateForm(instance=request.user)
    return render(request, 'accounts/profile.html', {'form': form})


@login_required
def booking_history(request):
    if request.user.is_mechanic:
        requests = ServiceRequest.objects.filter(
            mechanic=request.user
        ).order_by('-created_at')
        return render(request, 'mechanics/history.html', {'requests': requests})

    requests = ServiceRequest.objects.filter(
        customer=request.user
    ).order_by('-created_at')
    return render(request, 'users/history.html', {'requests': requests})
