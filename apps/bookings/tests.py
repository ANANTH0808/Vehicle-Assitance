"""
bookings app tests — service request lifecycle, matching logic, reviews, payments
"""
import json
from decimal import Decimal
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

from apps.mechanics.models import MechanicProfile
from apps.bookings.models import ServiceRequest, Review
from apps.bookings.utils import haversine_distance, find_nearby_mechanics

User = get_user_model()


# ─────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────

def make_customer(email='cust@test.com', phone='9000000001'):
    return User.objects.create_user(
        email=email, password='Pass@1234', name='Alice', phone=phone)


def make_mechanic(email='mech@test.com', phone='9000000002',
                  lat=12.9716, lng=77.5946, verified=True, available=True):
    u = User.objects.create_user(
        email=email, password='Pass@1234', name='Bob',
        phone=phone, role=User.Role.MECHANIC)
    MechanicProfile.objects.create(
        user=u, is_verified=verified, is_available=available,
        current_latitude=lat, current_longitude=lng,
        vehicle_types_supported='all')
    return u


def make_request(customer, status='requested', lat=12.9716, lng=77.5946):
    return ServiceRequest.objects.create(
        customer=customer,
        vehicle_type='two_wheeler',
        issue_type='flat_tyre',
        description='Flat tyre on highway',
        status=status,
        user_latitude=lat,
        user_longitude=lng,
        user_address='MG Road, Bangalore',
    )


# ─────────────────────────────────────────────
# Haversine distance util
# ─────────────────────────────────────────────

class HaversineTest(TestCase):

    def test_same_point_is_zero(self):
        d = haversine_distance(12.9716, 77.5946, 12.9716, 77.5946)
        self.assertAlmostEqual(d, 0.0, places=3)

    def test_bangalore_to_chennai(self):
        d = haversine_distance(12.9716, 77.5946, 13.0827, 80.2707)
        self.assertGreater(d, 280)
        self.assertLess(d, 310)

    def test_nearby_points(self):
        # ~1 km apart
        d = haversine_distance(12.9716, 77.5946, 12.9800, 77.5946)
        self.assertAlmostEqual(d, 0.93, delta=0.1)

    def test_symmetry(self):
        d1 = haversine_distance(12.9716, 77.5946, 13.0, 77.6)
        d2 = haversine_distance(13.0, 77.6, 12.9716, 77.5946)
        self.assertAlmostEqual(d1, d2, places=6)


# ─────────────────────────────────────────────
# Nearby mechanic matching
# ─────────────────────────────────────────────

class NearbyMechanicTest(TestCase):

    def setUp(self):
        # mechanic 2 km away
        self.m_near = make_mechanic(email='near@t.com', phone='9001', lat=12.9880, lng=77.5946)
        # mechanic 15 km away (outside radius)
        self.m_far = make_mechanic(email='far@t.com', phone='9002', lat=13.1, lng=77.6)
        # offline mechanic (same spot as near)
        self.m_offline = make_mechanic(email='off@t.com', phone='9003', lat=12.9880, lng=77.5946, available=False)
        # unverified mechanic
        self.m_unverified = make_mechanic(email='unv@t.com', phone='9004', lat=12.9880, lng=77.5946, verified=False)

    def test_only_nearby_verified_online_returned(self):
        results = find_nearby_mechanics(12.9716, 77.5946, radius_km=10)
        mechanic_users = [p.user for p, _ in results]
        self.assertIn(self.m_near, mechanic_users)
        self.assertNotIn(self.m_far, mechanic_users)
        self.assertNotIn(self.m_offline, mechanic_users)
        self.assertNotIn(self.m_unverified, mechanic_users)

    def test_results_sorted_by_distance(self):
        make_mechanic(email='mid@t.com', phone='9005', lat=12.975, lng=77.5946)
        results = find_nearby_mechanics(12.9716, 77.5946, radius_km=10)
        distances = [d for _, d in results]
        self.assertEqual(distances, sorted(distances))

    def test_empty_when_no_mechanics(self):
        MechanicProfile.objects.update(is_available=False)
        results = find_nearby_mechanics(12.9716, 77.5946)
        self.assertEqual(len(results), 0)

    def test_nearby_json_endpoint_requires_auth(self):
        r = self.client.get('/mechanics/nearby/?lat=12.9716&lng=77.5946')
        self.assertEqual(r.status_code, 302)

    def test_nearby_json_endpoint_returns_data(self):
        cust = make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get('/mechanics/nearby/?lat=12.9716&lng=77.5946')
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertIn('mechanics', data)
        self.assertIn('count', data)

    def test_nearby_missing_lat_lng_returns_400(self):
        make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get('/mechanics/nearby/')
        self.assertEqual(r.status_code, 400)


# ─────────────────────────────────────────────
# Service request — creation
# ─────────────────────────────────────────────

class ServiceRequestCreateTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')
        self.url = reverse('bookings:request_service')

    def test_page_loads(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_mechanic_cannot_access_request_page(self):
        mech = make_mechanic()
        self.client.login(username='mech@test.com', password='Pass@1234')
        r = self.client.get(self.url)
        self.assertRedirects(r, reverse('mechanics:dashboard'), fetch_redirect_response=False)

    def test_submit_with_gps_coords(self):
        r = self.client.post(self.url, {
            'vehicle_type': 'two_wheeler', 'issue_type': 'flat_tyre',
            'description': 'Flat tyre', 'user_latitude': '12.9716',
            'user_longitude': '77.5946', 'user_address': 'MG Road',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        sr = ServiceRequest.objects.filter(customer=self.cust).first()
        self.assertIsNotNone(sr)
        self.assertEqual(sr.status, 'requested')
        self.assertEqual(sr.vehicle_type, 'two_wheeler')

    def test_submit_with_address_only_no_gps(self):
        r = self.client.post(self.url, {
            'vehicle_type': 'four_wheeler', 'issue_type': 'battery_dead',
            'description': '', 'user_latitude': '', 'user_longitude': '',
            'user_address': 'Koramangala, Bangalore',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        sr = ServiceRequest.objects.filter(customer=self.cust).first()
        self.assertIsNotNone(sr)
        self.assertIsNone(sr.user_latitude)

    def test_submit_with_neither_address_nor_gps_fails(self):
        r = self.client.post(self.url, {
            'vehicle_type': 'two_wheeler', 'issue_type': 'flat_tyre',
            'description': 'x', 'user_latitude': '', 'user_longitude': '',
            'user_address': '',
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(ServiceRequest.objects.filter(customer=self.cust).exists())

    def test_duplicate_active_request_blocked(self):
        make_request(self.cust, status='requested')
        r = self.client.post(self.url, {
            'vehicle_type': 'two_wheeler', 'issue_type': 'flat_tyre',
            'description': 'Another', 'user_latitude': '12.9716',
            'user_longitude': '77.5946', 'user_address': 'MG Road',
        }, follow=True)
        # Should redirect to existing booking, not create a new one
        self.assertEqual(ServiceRequest.objects.filter(customer=self.cust).count(), 1)

    def test_all_vehicle_types_accepted(self):
        for vt in ['two_wheeler', 'four_wheeler', 'heavy']:
            r = self.client.post(self.url, {
                'vehicle_type': vt, 'issue_type': 'flat_tyre',
                'description': '', 'user_latitude': '12.9716',
                'user_longitude': '77.5946', 'user_address': 'Test',
            }, follow=True)
            ServiceRequest.objects.filter(customer=self.cust).delete()

    def test_all_issue_types_accepted(self):
        for it in ['flat_tyre', 'engine_failure', 'battery_dead', 'fuel_empty',
                   'brake_issue', 'overheating', 'accident', 'electrical', 'other']:
            r = self.client.post(self.url, {
                'vehicle_type': 'two_wheeler', 'issue_type': it,
                'description': '', 'user_latitude': '12.9716',
                'user_longitude': '77.5946', 'user_address': 'Test',
            }, follow=True)
            ServiceRequest.objects.filter(customer=self.cust).delete()


# ─────────────────────────────────────────────
# Booking detail & status polling
# ─────────────────────────────────────────────

class BookingDetailTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.sr = make_request(self.cust)
        self.url = reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk})

    def test_customer_can_view_own_booking(self):
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_other_customer_cannot_view_booking(self):
        other = make_customer(email='other@t.com', phone='9000000099')
        self.client.login(username='other@t.com', password='Pass@1234')
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 404)

    def test_anonymous_redirected(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 302)

    def test_status_json_endpoint(self):
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(reverse('bookings:booking_status_json', kwargs={'pk': self.sr.pk}))
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertEqual(data['status'], 'requested')
        self.assertIn('status_label', data)

    def test_status_json_with_assigned_mechanic(self):
        self.sr.mechanic = self.mech
        self.sr.status = 'accepted'
        self.sr.save()
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(reverse('bookings:booking_status_json', kwargs={'pk': self.sr.pk}))
        data = json.loads(r.content)
        self.assertEqual(data['status'], 'accepted')
        self.assertIsNotNone(data['mechanic'])
        self.assertEqual(data['mechanic']['name'], 'Bob')


# ─────────────────────────────────────────────
# Full booking workflow — E2E
# ─────────────────────────────────────────────

class FullBookingWorkflowTest(TestCase):
    """
    Simulates the complete flow:
    customer submits → mechanic accepts → on_the_way → arrived
    → in_progress → completed → customer reviews
    """

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.cust_client = Client()
        self.mech_client = Client()
        self.cust_client.login(username='cust@test.com', password='Pass@1234')
        self.mech_client.login(username='mech@test.com', password='Pass@1234')

    def _post_json(self, client, url, data):
        return client.post(url, json.dumps(data), content_type='application/json')

    def test_full_flow(self):
        # 1. Customer submits request
        r = self.cust_client.post(reverse('bookings:request_service'), {
            'vehicle_type': 'two_wheeler', 'issue_type': 'flat_tyre',
            'description': 'Flat tyre on MG Road',
            'user_latitude': '12.9716', 'user_longitude': '77.5946',
            'user_address': 'MG Road, Bangalore',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        sr = ServiceRequest.objects.get(customer=self.cust)
        self.assertEqual(sr.status, 'requested')

        # 2. Mechanic accepts
        r = self._post_json(self.mech_client, f'/mechanic/accept-request/{sr.pk}/', {})
        self.assertEqual(r.status_code, 200)
        data = json.loads(r.content)
        self.assertEqual(data['status'], 'accepted')
        sr.refresh_from_db()
        self.assertEqual(sr.mechanic, self.mech)

        # 3. Mechanic sets price
        r = self._post_json(self.mech_client, f'/booking/{sr.pk}/set-price/', {'price': 350})
        self.assertEqual(r.status_code, 200)
        sr.refresh_from_db()
        self.assertEqual(float(sr.price), 350.0)

        # 4. Status progression: on_the_way → arrived → in_progress → completed
        for step in ['on_the_way', 'arrived', 'in_progress', 'completed']:
            r = self._post_json(self.mech_client, f'/mechanic/update-status/{sr.pk}/', {'status': step})
            self.assertEqual(r.status_code, 200, f'Failed at step: {step}')
            sr.refresh_from_db()
            self.assertEqual(sr.status, step)

        # 5. Verify mechanic earnings updated
        profile = self.mech.mechanic_profile
        profile.refresh_from_db()
        self.assertEqual(profile.total_jobs, 1)
        self.assertEqual(float(profile.total_earnings), 350.0)

        # 6. Customer submits review
        r = self.cust_client.post(
            reverse('bookings:booking_detail', kwargs={'pk': sr.pk}),
            {'submit_review': '1', 'rating': '5', 'comment': 'Excellent service, very fast!'},
            follow=True
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Review.objects.filter(service_request=sr).exists())
        review = Review.objects.get(service_request=sr)
        self.assertEqual(review.rating, 5)
        self.assertEqual(review.mechanic, self.mech)

        # 7. Verify mechanic rating updated
        profile.refresh_from_db()
        self.assertEqual(float(profile.rating), 5.0)

    def test_invalid_status_transition_rejected(self):
        sr = make_request(self.cust)
        sr.mechanic = self.mech
        sr.status = 'accepted'
        sr.save()
        # Try skipping to 'completed' directly — should be rejected
        r = self._post_json(self.mech_client, f'/mechanic/update-status/{sr.pk}/', {'status': 'completed'})
        self.assertEqual(r.status_code, 400)
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'accepted')

    def test_mechanic_cannot_update_another_mechanics_job(self):
        mech2 = make_mechanic(email='m2@t.com', phone='9009')
        c2 = Client()
        c2.login(username='m2@t.com', password='Pass@1234')
        sr = make_request(self.cust)
        sr.mechanic = self.mech
        sr.status = 'accepted'
        sr.save()
        r = self._post_json(c2, f'/mechanic/update-status/{sr.pk}/', {'status': 'on_the_way'})
        self.assertEqual(r.status_code, 404)


# ─────────────────────────────────────────────
# Cancellation
# ─────────────────────────────────────────────

class CancellationTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')

    def _cancel(self, sr, reason='Test cancel'):
        return self.client.post(
            reverse('bookings:cancel_request', kwargs={'pk': sr.pk}),
            json.dumps({'reason': reason}),
            content_type='application/json'
        )

    def test_cancel_requested(self):
        sr = make_request(self.cust, status='requested')
        r = self._cancel(sr)
        self.assertEqual(r.status_code, 200)
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'cancelled')
        self.assertEqual(sr.cancel_reason, 'Test cancel')

    def test_cancel_accepted(self):
        sr = make_request(self.cust, status='accepted')
        r = self._cancel(sr)
        self.assertEqual(r.status_code, 200)
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'cancelled')

    def test_cannot_cancel_in_progress(self):
        sr = make_request(self.cust, status='in_progress')
        r = self._cancel(sr)
        self.assertEqual(r.status_code, 400)
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'in_progress')

    def test_cannot_cancel_completed(self):
        sr = make_request(self.cust, status='completed')
        r = self._cancel(sr)
        self.assertEqual(r.status_code, 400)

    def test_other_customer_cannot_cancel(self):
        other = make_customer(email='o@t.com', phone='9000999999')
        other_client = Client()
        other_client.login(username='o@t.com', password='Pass@1234')
        sr = make_request(self.cust, status='requested')
        r = other_client.post(
            reverse('bookings:cancel_request', kwargs={'pk': sr.pk}),
            json.dumps({'reason': 'hack'}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 404)


# ─────────────────────────────────────────────
# Price setting
# ─────────────────────────────────────────────

class PriceTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.sr = make_request(self.cust)
        self.sr.mechanic = self.mech
        self.sr.status = 'in_progress'
        self.sr.save()
        self.mech_client = Client()
        self.mech_client.login(username='mech@test.com', password='Pass@1234')

    def _set_price(self, price):
        return self.mech_client.post(
            reverse('bookings:set_price', kwargs={'pk': self.sr.pk}),
            json.dumps({'price': price}),
            content_type='application/json'
        )

    def test_mechanic_can_set_valid_price(self):
        r = self._set_price(500)
        self.assertEqual(r.status_code, 200)
        self.sr.refresh_from_db()
        self.assertEqual(float(self.sr.price), 500.0)

    def test_zero_price_rejected(self):
        r = self._set_price(0)
        self.assertEqual(r.status_code, 400)

    def test_negative_price_rejected(self):
        r = self._set_price(-100)
        self.assertEqual(r.status_code, 400)

    def test_customer_cannot_set_price(self):
        cust_client = Client()
        cust_client.login(username='cust@test.com', password='Pass@1234')
        r = cust_client.post(
            reverse('bookings:set_price', kwargs={'pk': self.sr.pk}),
            json.dumps({'price': 100}),
            content_type='application/json'
        )
        self.assertEqual(r.status_code, 403)


# ─────────────────────────────────────────────
# Review
# ─────────────────────────────────────────────

class ReviewTest(TestCase):

    def setUp(self):
        self.cust = make_customer()
        self.mech = make_mechanic()
        self.sr = make_request(self.cust, status='completed')
        self.sr.mechanic = self.mech
        self.sr.save()
        self.client.login(username='cust@test.com', password='Pass@1234')

    def test_submit_review(self):
        r = self.client.post(
            reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk}),
            {'submit_review': '1', 'rating': '4', 'comment': 'Good job'},
            follow=True
        )
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Review.objects.filter(service_request=self.sr).exists())

    def test_cannot_review_twice(self):
        Review.objects.create(
            service_request=self.sr, customer=self.cust,
            mechanic=self.mech, rating=5, comment='First review'
        )
        r = self.client.post(
            reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk}),
            {'submit_review': '1', 'rating': '1', 'comment': 'Second attempt'},
            follow=True
        )
        self.assertEqual(Review.objects.filter(service_request=self.sr).count(), 1)

    def test_rating_updates_mechanic_profile(self):
        self.client.post(
            reverse('bookings:booking_detail', kwargs={'pk': self.sr.pk}),
            {'submit_review': '1', 'rating': '3', 'comment': ''},
            follow=True
        )
        self.mech.mechanic_profile.refresh_from_db()
        self.assertEqual(float(self.mech.mechanic_profile.rating), 3.0)
