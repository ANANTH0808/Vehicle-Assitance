"""
mechanics app tests — registration, dashboard, availability, accept/reject
"""
import json
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from apps.mechanics.models import MechanicProfile
from apps.bookings.models import ServiceRequest

User = get_user_model()


def make_customer(email='c@t.com', phone='9000000001'):
    return User.objects.create_user(email=email, password='Pass@1234', name='Cust', phone=phone)


def make_mechanic(email='m@t.com', phone='9000000002', verified=True, available=False):
    u = User.objects.create_user(
        email=email, password='Pass@1234', name='Mech', phone=phone, role=User.Role.MECHANIC)
    MechanicProfile.objects.create(
        user=u, is_verified=verified, is_available=available,
        vehicle_types_supported='all', experience_years=3)
    return u


def make_request(customer, status='requested'):
    return ServiceRequest.objects.create(
        customer=customer, vehicle_type='two_wheeler',
        issue_type='flat_tyre', description='Test',
        status=status, user_latitude=12.97, user_longitude=77.59,
        user_address='Test Street')


# ─────────────────────────────────────────────
# Mechanic registration
# ─────────────────────────────────────────────

class MechanicRegistrationTest(TestCase):

    def test_register_page_loads(self):
        r = self.client.get(reverse('mechanics:register'))
        self.assertEqual(r.status_code, 200)

    def test_register_creates_user_and_profile(self):
        r = self.client.post(reverse('mechanics:register'), {
            'name': 'Joe Mechanic', 'email': 'joe@test.com',
            'phone': '9111111111', 'password': 'Pass@1234',
            'confirm_password': 'Pass@1234',
            'vehicle_types_supported': 'all',
            'experience_years': 5, 'bio': 'Expert mechanic',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.filter(email='joe@test.com').exists())
        u = User.objects.get(email='joe@test.com')
        self.assertEqual(u.role, User.Role.MECHANIC)
        self.assertTrue(hasattr(u, 'mechanic_profile'))
        self.assertFalse(u.mechanic_profile.is_verified)  # starts unverified

    def test_new_mechanic_is_not_verified(self):
        self.client.post(reverse('mechanics:register'), {
            'name': 'X', 'email': 'x@test.com', 'phone': '9222222222',
            'password': 'Pass@1234', 'confirm_password': 'Pass@1234',
            'vehicle_types_supported': 'two_wheeler', 'experience_years': 1,
        })
        u = User.objects.get(email='x@test.com')
        self.assertFalse(u.mechanic_profile.is_verified)
        self.assertFalse(u.mechanic_profile.is_available)


# ─────────────────────────────────────────────
# Mechanic dashboard
# ─────────────────────────────────────────────

class MechanicDashboardTest(TestCase):

    def setUp(self):
        self.mech = make_mechanic()
        self.client.login(username='m@t.com', password='Pass@1234')

    def test_dashboard_loads(self):
        r = self.client.get(reverse('mechanics:dashboard'))
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, 'mechanics/dashboard.html')

    def test_customer_cannot_access_mechanic_dashboard(self):
        make_customer()
        c = Client()
        c.login(username='c@t.com', password='Pass@1234')
        r = c.get(reverse('mechanics:dashboard'))
        # Should redirect to customer dashboard
        self.assertRedirects(r, reverse('accounts:dashboard'), fetch_redirect_response=False)

    def test_pending_requests_visible(self):
        cust = make_customer()
        sr = make_request(cust, status='requested')
        r = self.client.get(reverse('mechanics:dashboard'))
        self.assertContains(r, 'Flat')  # issue type label

    def test_unverified_mechanic_sees_warning(self):
        unv = make_mechanic(email='u@t.com', phone='9009', verified=False)
        c = Client()
        c.login(username='u@t.com', password='Pass@1234')
        r = c.get(reverse('mechanics:dashboard'))
        self.assertContains(r, 'Pending Verification')


# ─────────────────────────────────────────────
# Availability toggle
# ─────────────────────────────────────────────

class AvailabilityToggleTest(TestCase):

    def setUp(self):
        self.mech = make_mechanic()
        self.client.login(username='m@t.com', password='Pass@1234')
        self.url = reverse('mechanics:toggle_availability')

    def _toggle(self, lat=None, lng=None):
        body = {}
        if lat: body['latitude'] = lat
        if lng: body['longitude'] = lng
        return self.client.post(self.url, json.dumps(body), content_type='application/json')

    def test_toggle_offline_to_online(self):
        r = self._toggle(lat=12.97, lng=77.59)
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertTrue(data['is_available'])
        self.mech.mechanic_profile.refresh_from_db()
        self.assertTrue(self.mech.mechanic_profile.is_available)

    def test_toggle_online_to_offline_clears_location(self):
        self.mech.mechanic_profile.is_available = True
        self.mech.mechanic_profile.current_latitude = 12.97
        self.mech.mechanic_profile.current_longitude = 77.59
        self.mech.mechanic_profile.save()
        r = self._toggle()
        self.assertEqual(r.status_code, 200)
        self.mech.mechanic_profile.refresh_from_db()
        self.assertFalse(self.mech.mechanic_profile.is_available)
        self.assertIsNone(self.mech.mechanic_profile.current_latitude)

    def test_toggle_updates_location_when_going_online(self):
        r = self._toggle(lat=13.08, lng=80.27)
        self.mech.mechanic_profile.refresh_from_db()
        self.assertAlmostEqual(float(self.mech.mechanic_profile.current_latitude), 13.08)

    def test_customer_cannot_toggle_availability(self):
        make_customer()
        c = Client()
        c.login(username='c@t.com', password='Pass@1234')
        r = c.post(self.url, json.dumps({}), content_type='application/json')
        self.assertEqual(r.status_code, 403)

    def test_requires_post(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 405)


# ─────────────────────────────────────────────
# Accept request
# ─────────────────────────────────────────────

class AcceptRequestTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic(verified=True, available=True)
        self.mech.mechanic_profile.current_latitude = 12.97
        self.mech.mechanic_profile.current_longitude = 77.59
        self.mech.mechanic_profile.save()
        self.client.login(username='m@t.com', password='Pass@1234')

    def _accept(self, pk):
        return self.client.post(f'/mechanic/accept-request/{pk}/', content_type='application/json')

    def test_accept_valid_request(self):
        sr = make_request(self.cust)
        r = self._accept(sr.pk)
        self.assertEqual(r.status_code, 200)
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'accepted')
        self.assertEqual(sr.mechanic, self.mech)

    def test_unverified_mechanic_cannot_accept(self):
        unv = make_mechanic(email='u@t.com', phone='9009', verified=False)
        c = Client()
        c.login(username='u@t.com', password='Pass@1234')
        sr = make_request(self.cust)
        r = c.post(f'/mechanic/accept-request/{sr.pk}/', content_type='application/json')
        self.assertEqual(r.status_code, 403)
        sr.refresh_from_db()
        self.assertIsNone(sr.mechanic)

    def test_cannot_accept_already_accepted_request(self):
        sr = make_request(self.cust, status='accepted')
        sr.mechanic = self.cust  # already taken by someone
        sr.save()
        r = self._accept(sr.pk)
        self.assertEqual(r.status_code, 404)

    def test_mechanic_with_active_job_cannot_double_accept(self):
        sr1 = make_request(self.cust)
        self._accept(sr1.pk)  # accept first

        cust2 = make_customer(email='c2@t.com', phone='9000000099')
        sr2 = make_request(cust2)
        r = self._accept(sr2.pk)
        self.assertEqual(r.status_code, 400)
        data = json.loads(r.content)
        self.assertIn('active job', data.get('error', '').lower())

    def test_customer_cannot_accept_request(self):
        c = Client()
        c.login(username='c@t.com', password='Pass@1234')
        sr = make_request(self.cust)
        r = c.post(f'/mechanic/accept-request/{sr.pk}/', content_type='application/json')
        self.assertEqual(r.status_code, 403)


# ─────────────────────────────────────────────
# Location update
# ─────────────────────────────────────────────

class LocationUpdateTest(TestCase):

    def setUp(self):
        self.mech = make_mechanic()
        self.client.login(username='m@t.com', password='Pass@1234')

    def test_update_location(self):
        r = self.client.post(
            reverse('mechanics:update_location'),
            json.dumps({'latitude': 13.05, 'longitude': 80.21}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 200)
        self.mech.mechanic_profile.refresh_from_db()
        self.assertAlmostEqual(float(self.mech.mechanic_profile.current_latitude), 13.05)

    def test_invalid_location_rejected(self):
        r = self.client.post(
            reverse('mechanics:update_location'),
            json.dumps({'latitude': 'abc', 'longitude': 'xyz'}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 400)

    def test_missing_fields_rejected(self):
        r = self.client.post(
            reverse('mechanics:update_location'),
            json.dumps({}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 400)


# ─────────────────────────────────────────────
# Pending requests JSON (polling endpoint)
# ─────────────────────────────────────────────

class PendingRequestsPollingTest(TestCase):

    def setUp(self):
        self.mech = make_mechanic()
        self.client.login(username='m@t.com', password='Pass@1234')

    def test_returns_only_unassigned_requested(self):
        cust = make_customer()
        sr1 = make_request(cust, status='requested')
        sr2 = make_request(cust, status='accepted')  # already taken — should not appear
        ServiceRequest.objects.filter(pk=sr2.pk).update(mechanic=self.mech)

        r = self.client.get(reverse('mechanics:pending_requests_json'))
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        ids = [req['id'] for req in data['requests']]
        self.assertIn(sr1.pk, ids)
        self.assertNotIn(sr2.pk, ids)

    def test_customer_cannot_access_polling(self):
        make_customer()
        c = Client()
        c.login(username='c@t.com', password='Pass@1234')
        r = c.get(reverse('mechanics:pending_requests_json'))
        self.assertEqual(r.status_code, 403)
