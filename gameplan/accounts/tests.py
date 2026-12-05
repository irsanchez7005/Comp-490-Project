from datetime import datetime, time, timedelta, timezone as datetime_timezone
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from facility.models import Booking, Facility, Instructor, TimeSlot
from .models import Profile, User, VerificationCode
from .forms import EmailLoginForm

@override_settings(TIME_ZONE="UTC")
class MyGamePlanTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="dashboard-golfer", email="dashboard@example.com")
        cls.other_user = User.objects.create_user(username="other-golfer", email="other@example.com")
        cls.now = datetime(2026, 12, 7, 17, 0, tzinfo=datetime_timezone.utc)
        cls.course = Facility.objects.create(
            facility_name="Van Nuys Golf Course", official_name="Van Nuys Golf Club",
            street_address="6550 Odessa Ave", city="Van Nuys", zip_code="91406", sport_type="Golf",
        )

    def create_booking(self, days_ahead, hour, **fields):
        slot = TimeSlot.objects.create(
            facility=self.course, date=self.now.date() + timedelta(days=days_ahead),
            start_time=time(hour), price_per_player=Decimal("25.00"), holes=18,
        )
        return Booking.objects.create(slot=slot, **fields)

    def get_dashboard(self):
        self.client.force_login(self.user)
        with patch("django.utils.timezone.now", return_value=self.now):
            return self.client.get(reverse("my_gameplan"))

    def test_dashboard_requires_login(self):
        url = reverse("my_gameplan")
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_only_own_confirmed_upcoming_course_bookings_are_shown(self):
        upcoming = self.create_booking(0, 10, user=self.user, num_players=2, total=Decimal("54.75"))
        excluded = [
            self.create_booking(1, 10, user=self.other_user),
            self.create_booking(1, 11, user=self.user, status=Booking.Status.CANCELLED),
            self.create_booking(-1, 10, user=self.user),
            self.create_booking(0, 8, user=self.user),
            self.create_booking(0, 9, user=self.user),
        ]
        lesson = self.create_booking(1, 12, user=self.user)
        lesson.slot.instructor = Instructor.objects.create(
            facility=self.course, first_name="Ava", last_name="Smith",
            location="Van Nuys", lesson_type="Golf", hourly_price=40, rating=0,
        )
        lesson.slot.save(update_fields=["instructor"])
        excluded.append(lesson)
        response = self.get_dashboard()
        self.assertEqual(response.context["upcoming_count"], 1)
        self.assertEqual(list(response.context["upcoming_bookings"]), [upcoming])
        self.assertNotContains(response, "No upcoming bookings")
        for value in ("Van Nuys Golf Club", "Mon, Dec 7, 2026", "10:00 AM", "2 players",
                      "18 holes", "Confirmed", "$54.75 total"):
            self.assertContains(response, value)
        for booking in excluded:
            self.assertNotContains(response, reverse("booking_confirmation", args=[booking.pk]))

    def test_summary_counts_all_but_only_the_next_five_are_listed_in_order(self):
        last = self.create_booking(4, 8, user=self.user)
        later_today = self.create_booking(0, 14, user=self.user)
        first = self.create_booking(0, 11, user=self.user)
        tomorrow = self.create_booking(1, 8, user=self.user)
        midweek = self.create_booking(2, 8, user=self.user)
        next_day = self.create_booking(3, 8, user=self.user)
        response = self.get_dashboard()
        self.assertEqual(response.context["upcoming_count"], 6)
        self.assertEqual(list(response.context["upcoming_bookings"]),
                         [first, later_today, tomorrow, midweek, next_day])
        self.assertNotContains(response, reverse("booking_confirmation", args=[last.pk]))

    def test_no_upcoming_bookings_shows_message_and_one_tee_time_link(self):
        past = self.create_booking(-1, 10, user=self.user)
        cancelled = self.create_booking(1, 10, user=self.user, status=Booking.Status.CANCELLED)

        response = self.get_dashboard()
        self.assertEqual(response.context["upcoming_count"], 0)
        self.assertContains(
            response, '<p class="dashboard-bookings-empty muted">No upcoming bookings</p>', html=True,
        )
        self.assertContains(response, "Book a Tee Time", count=1)
        self.assertContains(
            response, f'<a class="btn" href="{reverse("courses")}">Book a Tee Time</a>', html=True,
        )
        self.assertContains(response, f'''
            <div class="dashboard-booking-heading">
              <h2 id="upcoming-title">Upcoming</h2>
              <a class="btn btn-light" href="{reverse('my_bookings')}">View All Bookings</a>
            </div>
        ''', html=True)

        history = self.client.get(reverse("my_bookings"))
        self.assertCountEqual(history.context["bookings"], [past, cancelled])

    def test_upcoming_cutoff_uses_los_angeles_date_across_utc_midnight(self):
        self.now = self.now.replace(hour=1)
        self.create_booking(-1, 16, user=self.user)
        self.create_booking(-1, 17, user=self.user)
        upcoming = self.create_booking(-1, 18, user=self.user)

        with timezone.override("Asia/Tokyo"):
            response = self.get_dashboard()

        self.assertEqual(response.context["upcoming_count"], 1)
        self.assertEqual(list(response.context["upcoming_bookings"]), [upcoming])

    def test_booking_links_open_confirmation_and_my_bookings(self):
        booking = self.create_booking(1, 10, user=self.user)
        response = self.get_dashboard()
        confirmation = reverse("booking_confirmation", args=[booking.pk])
        self.assertContains(response, f'<a class="btn" href="{confirmation}">View Booking</a>', html=True)
        self.assertContains(self.client.get(confirmation), f"Booking #{booking.pk}")
        all_bookings = reverse("my_bookings")
        self.assertContains(response, f'<a class="btn btn-light" href="{all_bookings}">View All Bookings</a>', html=True)
        self.assertContains(self.client.get(all_bookings), "Van Nuys Golf Club")

    def test_cancelling_upcoming_bookings_updates_dashboard_and_keeps_history(self):
        first = self.create_booking(1, 10, user=self.user)
        second = self.create_booking(2, 10, user=self.user)
        self.client.force_login(self.user)
        with patch("django.utils.timezone.now", return_value=self.now):
            dashboard = reverse("my_gameplan")
            self.assertEqual(self.client.get(dashboard).context["upcoming_count"], 2)
            for booking, remaining in ((first, [second]), (second, [])):
                history = self.client.post(reverse("cancel_booking", args=[booking.pk]), follow=True)
                self.assertRedirects(history, reverse("my_bookings"))
                booking.refresh_from_db()
                self.assertEqual(booking.status, Booking.Status.CANCELLED)
                self.assertCountEqual(history.context["bookings"], [first, second])
                self.assertNotContains(history, f"Cancel booking #{booking.pk}")
                self.assertContains(history, '<span class="status-pill cancelled">Cancelled</span>',
                                    count=2 - len(remaining), html=True)
                response = self.client.get(dashboard)
                self.assertIn("no-store", response.headers["Cache-Control"])
                self.assertEqual(response.context["upcoming_count"], len(remaining))
                self.assertEqual(list(response.context["upcoming_bookings"]), remaining)
                self.assertNotContains(response, reverse("booking_confirmation", args=[booking.pk]))
            self.assertContains(response, "No upcoming bookings")


class EditProfileTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="golfer", email="golfer@example.com",
            password="Test-golf-password-27", email_verified=True,
        )
        cls.other_user = User.objects.create_user(username="other", email="other@example.com")
        Profile.objects.create(user=cls.other_user, bio="Another golfer")

    def setUp(self):
        self.client.force_login(self.user)
        self.profile = Profile.objects.create(
            user=self.user, bio="Weekend golfer", city="Northridge",
            zip_code="91330", skill_level="Intermediate", handicap=Decimal("12.5"),
        )
        self.data = {
            'bio': self.profile.bio, 'city': self.profile.city,
            'zip_code': self.profile.zip_code, 'skill_level': self.profile.skill_level,
            'handicap': str(self.profile.handicap),
        }
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        self.enterContext(override_settings(MEDIA_ROOT=media.name))

    def image_upload(self, name="photo.png", image_format="PNG"):
        image = BytesIO()
        Image.new("RGB", (20, 20), "green").save(image, format=image_format)
        return SimpleUploadedFile(name, image.getvalue(), content_type=Image.MIME[image_format])

    def test_edit_popup_loads_existing_information(self):
        # Editing happens in a popup on the profile page; /profile/edit/ only receives the form.
        self.assertEqual(reverse('edit_profile'), '/profile/edit/')
        response = self.client.get(reverse('profile'))
        self.assertTemplateUsed(response, 'accounts/profile.html')
        self.assertContains(response, 'href="/profile/edit/" data-edit-open')  # the Edit Profile button
        self.assertContains(response, 'action="/profile/edit/"')
        self.assertContains(response, 'csrfmiddlewaretoken')
        self.assertContains(response, 'list="golf-skill-levels"')
        self.assertContains(response, '<option value="Intermediate">')
        self.assertNotContains(response, 'data-open-on-load')  # closed until the button is clicked
        for field, value in self.data.items():
            self.assertEqual(str(response.context['form'][field].value()), value)

    def test_old_edit_page_opens_the_popup(self):
        response = self.client.get(reverse('edit_profile'))
        self.assertRedirects(response, '/profile/?edit=1')
        self.assertContains(self.client.get('/profile/?edit=1'), 'data-open-on-load')

    def test_save_persists_after_refresh_and_login(self):
        self.data.update(bio="Learning to golf", city="Los Angeles", zip_code="90001-1234",
                         skill_level="Beginner", handicap="0.0")
        response = self.client.post(reverse('edit_profile'), self.data, follow=True)
        self.assertRedirects(response, reverse('profile'))
        self.assertContains(response, "Profile updated.")
        self.profile.refresh_from_db()
        for field, value in self.data.items():
            self.assertEqual(str(getattr(self.profile, field)), value)
        self.client.logout()
        response = self.client.post(reverse('login'), {
            'username': self.user.email, 'password': 'Test-golf-password-27',
        })
        self.assertRedirects(response, reverse('home'))
        for _ in range(2):
            response = self.client.get(reverse('profile'))
            for value in self.data.values():
                self.assertContains(response, value)

    def test_upload_replace_and_keep_images_when_editing_bio(self):
        for name, upload in (('avatar', self.image_upload()), ('cover_image', self.image_upload('cover.png'))):
            self.assertEqual(self.post_photo({name: upload}).status_code, 200)
        self.profile.refresh_from_db()
        for field in (self.profile.avatar, self.profile.cover_image):
            self.assertTrue(field.storage.exists(field.name))
            self.assertContains(self.client.get(reverse('profile')), field.url)
        old_avatar = self.profile.avatar.name
        cover = self.profile.cover_image.name
        self.post_photo({'avatar': self.image_upload('new-avatar.png')})
        self.profile.refresh_from_db()
        self.assertNotEqual(self.profile.avatar.name, old_avatar)
        self.assertFalse(self.profile.avatar.storage.exists(old_avatar))  # the replaced file is deleted
        avatar = self.profile.avatar.name
        # Saving the text fields leaves both photos alone, even if a photo is sneaked into the request.
        self.data['bio'] = 'An updated bio'
        self.client.post(reverse('edit_profile'), {**self.data, 'avatar-clear': 'on', 'cover_image': self.image_upload('x.png')})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, self.data['bio'])
        self.assertEqual(self.profile.city, self.data['city'])
        self.assertEqual(self.profile.skill_level, self.data['skill_level'])
        self.assertEqual(self.profile.avatar.name, avatar)
        self.assertEqual(self.profile.cover_image.name, cover)

    def test_optional_fields_and_image_removal(self):
        self.profile.avatar.save('avatar.png', self.image_upload())
        self.profile.cover_image.save('cover.png', self.image_upload())
        old_files = (self.profile.avatar.name, self.profile.cover_image.name)
        for name in ('avatar', 'cover_image'):
            self.assertEqual(self.post_photo({f'{name}-clear': 'on'}).status_code, 200)
        response = self.client.post(reverse('edit_profile'), {
            'bio': '', 'city': '', 'zip_code': '', 'skill_level': '', 'handicap': '',
        }, follow=True)
        self.assertRedirects(response, reverse('profile'))
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.avatar)
        self.assertFalse(self.profile.cover_image)
        for old in old_files:
            self.assertFalse(self.profile.avatar.storage.exists(old))  # removed photos are deleted from media/
        self.assertIsNone(self.profile.handicap)
        self.assertContains(response, '<div class="profile-avatar-xl">G</div>', html=True)
        self.assertContains(response, 'Not shared')

    def test_cancel_returns_without_saving(self):
        response = self.client.get(reverse('profile'))
        # The popup's Cancel button, and its ✕ which is also a plain link back to the profile
        self.assertContains(response, '<button class="btn btn-outline" type="button" data-edit-close>Cancel</button>', html=True)
        self.assertContains(response, 'class="edit-dialog-close" href="/profile/"')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, 'Weekend golfer')

    def test_invalid_save_reopens_the_popup_with_the_saved_page_behind_it(self):
        response = self.client.post(reverse('edit_profile'), {**self.data, 'city': 'Pasadena', 'zip_code': 'abc'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-open-on-load')
        self.assertContains(response, 'value="Pasadena"')  # what was typed stays in the popup
        self.assertEqual(response.context['profile'].city, 'Northridge')  # the page still shows the saved city

    def test_user_without_profile_can_edit(self):
        self.profile.delete()
        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(Profile.objects.filter(user=self.user).exists())
        Profile.objects.filter(user=self.user).delete()
        response = self.client.post(reverse('edit_profile'), self.data)
        self.assertRedirects(response, reverse('profile'))
        self.assertEqual(Profile.objects.get(user=self.user).bio, self.data['bio'])

    def test_login_and_csrf_are_required(self):
        self.client.logout()
        for method in (self.client.get, self.client.post):
            response = method(reverse('edit_profile'))
            self.assertRedirects(response, '/login/?next=/profile/edit/')
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.user)
        response = csrf_client.post(reverse('edit_profile'), self.data)
        self.assertEqual(response.status_code, 403)
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, 'Weekend golfer')

    def test_submitted_user_cannot_change_another_profile(self):
        response = self.client.post(reverse('edit_profile'), {
            **self.data, 'bio': 'My updated bio', 'user': self.other_user.pk,
            'user_id': self.other_user.pk,
        })
        self.assertRedirects(response, reverse('profile'))
        self.assertEqual(Profile.objects.get(user=self.other_user).bio, 'Another golfer')
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, 'My updated bio')

    def test_invalid_fields_show_errors_without_saving(self):
        invalid_values = [('zip_code', 'abcde'), ('zip_code', '1234'),
                          ('handicap', 'abc'), ('handicap', '54.1'), ('handicap', '-10.1'),
                          ('handicap', '12.34'), ('bio', 'x' * 501),
                          ('city', 'x' * 101), ('skill_level', 'x' * 21)]
        for field, value in invalid_values:
            with self.subTest(field=field, value=value):
                response = self.client.post(reverse('edit_profile'), {**self.data, field: value})
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context['form'].errors)
                self.assertContains(response, 'errorlist')
                self.profile.refresh_from_db()
                self.assertEqual(self.profile.bio, 'Weekend golfer')
                self.assertEqual(self.profile.zip_code, '91330')
                self.assertEqual(self.profile.handicap, Decimal('12.5'))

    def test_invalid_images_show_errors_without_saving(self):
        for field in ('avatar', 'cover_image'):
            corrupt = SimpleUploadedFile('fake.png', b'not an image', content_type='image/png')
            large = self.image_upload()
            large = SimpleUploadedFile('large.png', large.read() + b'\0' * (5 * 1024 * 1024),
                                       content_type='image/png')
            for upload in (corrupt, large, self.image_upload('photo.bmp', 'BMP')):
                with self.subTest(field=field, file=upload.name):
                    response = self.post_photo({field: upload})
                    self.assertEqual(response.status_code, 400)
                    self.assertTrue(response.json()['error'])
                    self.profile.refresh_from_db()
                    self.assertFalse(getattr(self.profile, field))

    def test_profile_text_is_escaped(self):
        response = self.client.post(reverse('edit_profile'), {
            **self.data, 'bio': '<script>alert(1)</script>',
        }, follow=True)
        self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')

    # --- Changing photos from the profile page (profile_photo view, used by profile_photos.js) ---

    def post_photo(self, data):
        return self.client.post(reverse('profile_photo'), data, HTTP_ACCEPT='application/json')

    def test_photo_upload_saves_immediately_and_keeps_the_other_photo(self):
        self.profile.cover_image.save('cover.png', self.image_upload('cover.png'))
        cover = self.profile.cover_image.name
        response = self.post_photo({'avatar': self.image_upload('avatar.png')})
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.avatar)
        self.assertEqual(self.profile.cover_image.name, cover)  # untouched
        self.assertEqual(response.json(), {'avatar_url': self.profile.avatar.url, 'cover_url': self.profile.cover_image.url})
        self.assertEqual(self.profile.bio, 'Weekend golfer')  # text fields untouched
        # the header avatar shows the new photo on every page, and so does the My GamePlan sidebar
        self.assertContains(self.client.get(reverse('home')), f'<img src="{self.profile.avatar.url}" alt="">', html=True)
        self.assertContains(self.client.get(reverse('my_gameplan')),
                            f'<div class="account-initial" aria-hidden="true"><img src="{self.profile.avatar.url}" alt=""></div>', html=True)

    def test_photo_remove(self):
        self.profile.avatar.save('avatar.png', self.image_upload())
        response = self.post_photo({'avatar-clear': 'on'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()['avatar_url'])
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.avatar)

    def test_photo_rejects_bad_files_with_a_message(self):
        response = self.post_photo({'avatar': self.image_upload('photo.bmp', 'BMP')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['error'], 'Choose a JPEG, PNG, GIF, or WebP image.')
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.avatar)

    def test_photo_needs_login_and_post(self):
        self.assertEqual(self.client.get(reverse('profile_photo')).status_code, 405)
        self.client.logout()
        response = self.client.post(reverse('profile_photo'), {'avatar-clear': 'on'})
        self.assertRedirects(response, '/login/?next=/profile/photo/')

    def test_account_pages_and_settings_still_work(self):
        for name in ('home', 'settings', 'my_gameplan', 'my_bookings', 'courses'):
            with self.subTest(page=name):
                self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        response = self.client.post(reverse('settings'), {'action': 'username', 'username': 'newgolfer'})
        self.assertRedirects(response, reverse('settings'))
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, 'newgolfer')
        self.assertEqual(self.user.email, 'golfer@example.com')
        self.assertTrue(self.user.email_verified)
        self.assertTrue(self.user.check_password('Test-golf-password-27'))
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.bio, 'Weekend golfer')

    def test_email_verification_still_works(self):
        self.client.logout()
        self.user.is_active = False
        self.user.email_verified = False
        self.user.save()
        verification = VerificationCode.objects.create(
            user=self.user, channel=VerificationCode.Channel.EMAIL,
            purpose=VerificationCode.Purpose.SIGNUP, code='123456',
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        session = self.client.session
        session['pending_user_id'] = self.user.pk
        session.save()
        response = self.client.post(reverse('verifyEmail'), {'code': '123456'})
        self.assertRedirects(response, reverse('login'))
        self.user.refresh_from_db()
        verification.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertTrue(self.user.email_verified)
        self.assertTrue(verification.used)

    def test_booking_and_cancellation_still_work(self):
        from facility.models import Booking, Facility, TimeSlot

        facility = Facility.objects.create(
            facility_name='Test course', street_address='123 Test St', city='Northridge',
            zip_code='91330', sport_type='Golf',
        )
        slot = TimeSlot.objects.create(
            facility=facility, date=timezone.localdate() + timedelta(days=1),
            start_time='09:00', price_per_player=Decimal('25.00'), max_players=4,
        )
        response = self.client.post(reverse('book_slot'), {
            'slot_id': slot.pk, 'golfers': 2, 'full_name': 'Test Golfer',
            'credit_card_num': '1111-2222-3333-4444', 'expiry': '12/99', 'cvv': '987',
        })
        self.assertRedirects(response, reverse('my_bookings'))
        booking = Booking.objects.get(user=self.user, slot=slot)
        self.assertEqual(booking.num_players, 2)
        self.assertEqual(booking.status, Booking.Status.CONFIRMED)
        response = self.client.post(reverse('cancel_booking', args=[booking.pk]))
        self.assertRedirects(response, reverse('my_bookings'))
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)

class EmailLoginFormTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user1 = User.objects.create_user(
            username='test1', email="test1@gmail.com", password='test1password123', email_verified=True, is_active=True
        )
        cls.user2 = User.objects.create_user(
            username='test2', email='test2@gmail.com', password='test2password123', email_verified=False, is_active=False
        )
        cls.user3 = User.objects.create_user(
            username='test3', email='test3@gmail.com', password='test3password123', email_verified=False, is_active=True
        )
        cls.user4 = User.objects.create_user(
            username='test4', email='test4@gmail.com', password='test4password123', email_verified=True, is_active=False
        )

    def test_active_verified_user_can_login(self):
        """User with verified email and active"""
        form = EmailLoginForm(data={'username': 'test1@gmail.com', 'password': 'test1password123'})
        self.assertTrue(form.is_valid())

    def test_unverified_user_with_correct_password_gets_unverified_error(self):
        """User with unverified email and not active"""
        form = EmailLoginForm(data={'username': 'test2@gmail.com', 'password':'test2password123'})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('__all__', code='unverified'))

    def test_active_unverified_user_can_login(self):
        """User with unverified email and active"""
        form = EmailLoginForm(data={'username':'test3@gmail.com', 'password': 'test3password123'})
        self.assertTrue(form.is_valid())

    def test_email_not_registered_gets_invalid_login(self):
        """User login with the email that is not in the database"""
        form = EmailLoginForm(data={'username': 'nobody@gmail.com', 'password': 'nobodytest123'})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('__all__', code='invalid_login'))

    def test_inactive_verified_user_gets_invalid_login(self):
        """User with verified email and not active"""
        form = EmailLoginForm(data={'username': 'test4@gmail.com', 'password': 'test4password123'})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('__all__', code='invalid_login'))

    def test_blank_email_with_any_password_gets_field_error(self):
        """User login with blank email and any password"""
        form = EmailLoginForm(data={'username': '', 'password': 'password123'})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('username', code='required'))

    def test_blank_password_with_verified_email_gets_field_error(self):
        """User login with email and blank password"""
        form = EmailLoginForm(data={'username': 'test1@gmail.com', 'password': ''})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('password', code='required'))

    def test_unverified_with_wrong_password_gets_invalid_login(self):
        """Unverified User login with wrong password"""
        form = EmailLoginForm(data={'username': 'test2@gmail.com', 'password': 'thisiswrongpassword1'})
        self.assertFalse(form.is_valid())
        self.assertTrue(form.has_error('__all__', code='invalid_login'))
