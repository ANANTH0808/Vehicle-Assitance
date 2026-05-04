"""
payments app tests — Razorpay flow, cash payment, security
"""
import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from apps.mechanics.models import MechanicProfile
from apps.bookings.models import ServiceRequest
from apps.payments.models import Payment

User = get_user_model()


def make_customer(email='c@t.com', phone='9000000001'):
    return User.objects.create_user(email=email, password='Pass@1234', name='Cust', phone=phone)


def make_mechanic(email='m@t.com', phone='9000000002'):
    u = User.objects.create_user(
        email=email, password='Pass@1234', name='Mech', phone=phone, role=User.Role.MECHANIC)
    MechanicProfile.objects.create(user=u, is_verified=True, vehicle_types_supported='all')
    return u


def make_completed_request(customer, mechanic, price=500):
    sr = ServiceRequest.objects.create(
        customer=customer, mechanic=mechanic,
        vehicle_type='two_wheeler', issue_type='flat_tyre',
        description='Test', status='completed',
        user_latitude=12.97, user_longitude=77.59,
        user_address='Test', price=price, is_paid=False)
    return sr


# ─────────────────────────────────────────────
# Payment model
# ─────────────────────────────────────────────

class PaymentModelTest(TestCase):

    def test_payment_str(self):
        cust = make_customer()
        mech = make_mechanic()
        sr = make_completed_request(cust, mech, 350)
        p = Payment.objects.create(service_request=sr, amount=350, status=Payment.Status.PENDING)
        self.assertIn('350', str(p))
        self.assertIn('pending', str(p))


# ─────────────────────────────────────────────
# Initiate payment page
# ─────────────────────────────────────────────

class InitiatePaymentTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.sr = make_completed_request(self.cust, self.mech, 500)
        self.client.login(username='c@t.com', password='Pass@1234')

    def test_payment_page_loads(self):
        r = self.client.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '500')

    def test_already_paid_redirects(self):
        self.sr.is_paid = True
        self.sr.save()
        r = self.client.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertRedirects(r, reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk}),
                             fetch_redirect_response=False)

    def test_no_price_redirects(self):
        self.sr.price = None
        self.sr.save()
        r = self.client.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertRedirects(r, reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk}),
                             fetch_redirect_response=False)

    def test_other_customer_cannot_pay(self):
        other = make_customer(email='o@t.com', phone='9999999999')
        c = Client()
        c.login(username='o@t.com', password='Pass@1234')
        r = c.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertEqual(r.status_code, 404)

    def test_non_completed_request_not_payable(self):
        self.sr.status = 'in_progress'
        self.sr.save()
        r = self.client.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertEqual(r.status_code, 404)

    def test_mechanic_cannot_access_payment_page(self):
        mc = Client()
        mc.login(username='m@t.com', password='Pass@1234')
        r = mc.get(reverse('payments:initiate', kwargs={'pk': self.sr.pk}))
        self.assertEqual(r.status_code, 404)


# ─────────────────────────────────────────────
# Cash payment
# ─────────────────────────────────────────────

class CashPaymentTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.sr = make_completed_request(self.cust, self.mech, 300)
        self.mech_client = Client()
        self.mech_client.login(username='m@t.com', password='Pass@1234')

    def test_mechanic_can_record_cash(self):
        r = self.mech_client.post(
            reverse('payments:cash', kwargs={'pk': self.sr.pk}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 200)
        self.sr.refresh_from_db()
        self.assertTrue(self.sr.is_paid)
        p = Payment.objects.get(service_request=self.sr)
        self.assertEqual(p.method, Payment.Method.CASH)
        self.assertEqual(p.status, Payment.Status.SUCCESS)

    def test_customer_cannot_record_cash(self):
        cust_client = Client()
        cust_client.login(username='c@t.com', password='Pass@1234')
        r = cust_client.post(
            reverse('payments:cash', kwargs={'pk': self.sr.pk}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 403)

    def test_wrong_mechanic_cannot_record_cash(self):
        m2 = make_mechanic(email='m2@t.com', phone='9999')
        c2 = Client()
        c2.login(username='m2@t.com', password='Pass@1234')
        r = c2.post(
            reverse('payments:cash', kwargs={'pk': self.sr.pk}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 404)
