"""
accounts app tests — auth, registration, profile, role routing
"""
from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model

User = get_user_model()


# ─────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────

def make_customer(**kw):
    defaults = dict(email='cust@test.com', password='Pass@1234', name='Alice Customer', phone='9000000001')
    defaults.update(kw)
    return User.objects.create_user(**defaults)


def make_mechanic(**kw):
    from apps.mechanics.models import MechanicProfile
    defaults = dict(email='mech@test.com', password='Pass@1234', name='Bob Mechanic', phone='9000000002', role=User.Role.MECHANIC)
    defaults.update(kw)
    u = User.objects.create_user(**defaults)
    MechanicProfile.objects.create(user=u)
    return u


# ─────────────────────────────────────────────
# User model
# ─────────────────────────────────────────────

class UserModelTest(TestCase):

    def test_create_customer(self):
        u = make_customer()
        self.assertEqual(u.role, User.Role.CUSTOMER)
        self.assertTrue(u.is_customer)
        self.assertFalse(u.is_mechanic)
        self.assertTrue(u.check_password('Pass@1234'))

    def test_create_mechanic(self):
        u = make_mechanic()
        self.assertEqual(u.role, User.Role.MECHANIC)
        self.assertTrue(u.is_mechanic)

    def test_create_superuser(self):
        su = User.objects.create_superuser(email='admin@test.com', password='admin123')
        self.assertTrue(su.is_staff)
        self.assertTrue(su.is_superuser)
        self.assertEqual(su.role, User.Role.ADMIN)

    def test_email_is_unique(self):
        make_customer()
        with self.assertRaises(Exception):
            make_customer()  # duplicate email

    def test_phone_is_unique(self):
        make_customer()
        with self.assertRaises(Exception):
            User.objects.create_user(email='other@test.com', password='x', name='X', phone='9000000001')

    def test_str_representation(self):
        u = make_customer()
        self.assertIn('Alice Customer', str(u))

    def test_missing_email_raises(self):
        with self.assertRaises(ValueError):
            User.objects.create_user(email='', password='x', name='X', phone='1234567890')


# ─────────────────────────────────────────────
# Registration
# ─────────────────────────────────────────────

class CustomerRegistrationTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.url = reverse('accounts:register')

    def test_register_page_loads(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Create Account')

    def test_register_success(self):
        r = self.client.post(self.url, {
            'name': 'New User', 'email': 'new@test.com',
            'phone': '9111111111', 'password': 'Pass@1234',
            'confirm_password': 'Pass@1234',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(User.objects.filter(email='new@test.com').exists())
        u = User.objects.get(email='new@test.com')
        self.assertEqual(u.role, User.Role.CUSTOMER)

    def test_register_password_mismatch(self):
        r = self.client.post(self.url, {
            'name': 'X', 'email': 'x@test.com', 'phone': '9222222222',
            'password': 'Pass@1234', 'confirm_password': 'Wrong@1234',
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(email='x@test.com').exists())

    def test_register_duplicate_email(self):
        make_customer()
        r = self.client.post(self.url, {
            'name': 'Dup', 'email': 'cust@test.com', 'phone': '9333333333',
            'password': 'Pass@1234', 'confirm_password': 'Pass@1234',
        })
        self.assertEqual(r.status_code, 200)
        self.assertEqual(User.objects.filter(email='cust@test.com').count(), 1)

    def test_register_redirects_if_logged_in(self):
        make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(self.url)
        self.assertRedirects(r, reverse('accounts:dashboard'), fetch_redirect_response=False)


# ─────────────────────────────────────────────
# Login / Logout
# ─────────────────────────────────────────────

class LoginTest(TestCase):

    def setUp(self):
        self.client = Client()
        self.url = reverse('accounts:login')
        make_customer()

    def test_login_page_loads(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)

    def test_login_success(self):
        r = self.client.post(self.url, {'username': 'cust@test.com', 'password': 'Pass@1234'}, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.context['user'].is_authenticated)

    def test_login_wrong_password(self):
        r = self.client.post(self.url, {'username': 'cust@test.com', 'password': 'wrong'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.context['user'].is_authenticated)

    def test_login_unknown_email(self):
        r = self.client.post(self.url, {'username': 'ghost@test.com', 'password': 'Pass@1234'})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.context['user'].is_authenticated)

    def test_logout(self):
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(reverse('accounts:logout'), follow=True)
        self.assertFalse(r.context['user'].is_authenticated)


# ─────────────────────────────────────────────
# Dashboard routing (role-based)
# ─────────────────────────────────────────────

class DashboardRoutingTest(TestCase):

    def test_customer_sees_customer_dashboard(self):
        make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')
        r = self.client.get(reverse('accounts:dashboard'))
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, 'users/dashboard.html')

    def test_mechanic_redirected_to_mechanic_dashboard(self):
        make_mechanic()
        self.client.login(username='mech@test.com', password='Pass@1234')
        r = self.client.get(reverse('accounts:dashboard'))
        self.assertRedirects(r, reverse('mechanics:dashboard'), fetch_redirect_response=False)

    def test_anonymous_redirected_to_login(self):
        r = self.client.get(reverse('accounts:dashboard'))
        self.assertIn('/accounts/login/', r['Location'])


# ─────────────────────────────────────────────
# Profile
# ─────────────────────────────────────────────

class ProfileTest(TestCase):

    def setUp(self):
        make_customer()
        self.client.login(username='cust@test.com', password='Pass@1234')

    def test_profile_page_loads(self):
        r = self.client.get(reverse('accounts:profile'))
        self.assertEqual(r.status_code, 200)

    def test_profile_update(self):
        r = self.client.post(reverse('accounts:profile'), {
            'name': 'Alice Updated', 'phone': '9000000001',
        }, follow=True)
        self.assertEqual(r.status_code, 200)
        u = User.objects.get(email='cust@test.com')
        self.assertEqual(u.name, 'Alice Updated')
