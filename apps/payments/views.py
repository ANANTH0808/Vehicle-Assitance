import json
import hmac
import hashlib

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from django.conf import settings

from apps.bookings.models import ServiceRequest
from .models import Payment

try:
    import razorpay
    RAZORPAY_AVAILABLE = True
except ImportError:
    RAZORPAY_AVAILABLE = False


def _get_razorpay_client():
    if not RAZORPAY_AVAILABLE:
        return None
    return razorpay.Client(
        auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
    )


@login_required
def initiate_payment(request, pk):
    service_request = get_object_or_404(
        ServiceRequest, pk=pk, customer=request.user, status='completed'
    )

    if service_request.is_paid:
        return redirect('bookings:booking_detail', pk=pk)

    if not service_request.price:
        return redirect('bookings:booking_detail', pk=pk)

    # Create or retrieve existing payment record
    payment, _ = Payment.objects.get_or_create(
        service_request=service_request,
        defaults={'amount': service_request.price, 'status': Payment.Status.PENDING}
    )

    razorpay_order = None
    if RAZORPAY_AVAILABLE and settings.RAZORPAY_KEY_ID:
        client = _get_razorpay_client()
        amount_paise = int(service_request.price * 100)
        razorpay_order = client.order.create({
            'amount': amount_paise,
            'currency': 'INR',
            'receipt': f'order_{pk}',
        })
        payment.razorpay_order_id = razorpay_order['id']
        payment.save(update_fields=['razorpay_order_id'])

    return render(request, 'payments/payment.html', {
        'service_request': service_request,
        'payment': payment,
        'razorpay_order': razorpay_order,
        'razorpay_key': settings.RAZORPAY_KEY_ID,
    })


@login_required
@require_POST
def verify_payment(request):
    try:
        data = json.loads(request.body)
        razorpay_order_id = data['razorpay_order_id']
        razorpay_payment_id = data['razorpay_payment_id']
        razorpay_signature = data['razorpay_signature']
    except (json.JSONDecodeError, KeyError):
        return JsonResponse({'error': 'Invalid data'}, status=400)

    payment = get_object_or_404(Payment, razorpay_order_id=razorpay_order_id)
    service_request = payment.service_request

    if service_request.customer != request.user:
        return JsonResponse({'error': 'Unauthorized'}, status=403)

    # Verify signature
    expected = hmac.new(
        settings.RAZORPAY_KEY_SECRET.encode(),
        f'{razorpay_order_id}|{razorpay_payment_id}'.encode(),
        hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected, razorpay_signature):
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=['status'])
        return JsonResponse({'error': 'Payment verification failed'}, status=400)

    payment.razorpay_payment_id = razorpay_payment_id
    payment.razorpay_signature = razorpay_signature
    payment.status = Payment.Status.SUCCESS
    payment.save()

    service_request.is_paid = True
    service_request.save(update_fields=['is_paid'])

    return JsonResponse({'status': 'success', 'message': 'Payment successful!'})


@login_required
@require_POST
def cash_payment(request, pk):
    """Mark job as paid via cash."""
    if not request.user.is_mechanic:
        return JsonResponse({'error': 'Unauthorized'}, status=403)
    service_request = get_object_or_404(
        ServiceRequest, pk=pk, mechanic=request.user, status='completed'
    )

    payment, _ = Payment.objects.get_or_create(
        service_request=service_request,
        defaults={'amount': service_request.price or 0, 'status': Payment.Status.PENDING}
    )
    payment.method = Payment.Method.CASH
    payment.status = Payment.Status.SUCCESS
    payment.save()

    service_request.is_paid = True
    service_request.save(update_fields=['is_paid'])

    return JsonResponse({'status': 'success', 'message': 'Cash payment recorded.'})
