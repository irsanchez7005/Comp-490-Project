"""
URL configuration for gameplan project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path
from accounts import views as user_views
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.views.generic import TemplateView
from facility import views as facility_views

""" This module defines the URL patterns for the gameplan project. It includes routes for various views such as home, courses, admin, user account management (registration, login, logout, profile), password reset, and facility-related views (facility list, facility detail, checkout, booking management). The urlpatterns list maps URL paths to their corresponding view functions or classes. Additionally, if the project is in DEBUG mode, it serves media files during development. """
urlpatterns = [
    path('notifications/', include('notifications.urls')),
    path('', facility_views.home, name='home'),
    path('courses/', facility_views.facility_list, name='courses'),
    path('admin/', admin.site.urls),
    path('register/', user_views.createAccount, name='createAccount'),
    path('login/', user_views.EmailLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(template_name='accounts/logout.html'), name='logout'),
    path('verify/', user_views.verifyEmail, name='verifyEmail'),
    path('verify/resend', user_views.resendCode, name='resendCode'),
    path('profile/', user_views.accountProfile, name='profile'),
    path('profile/edit/', user_views.editProfile, name='edit_profile'),
    path('profile/photo/', user_views.updateProfilePhoto, name='profile_photo'),
    path('my-gameplan/', login_required(TemplateView.as_view(
        template_name='accounts/my_gameplan/dashboard.html')), name='my_gameplan'),
    path('password-reset/',user_views.passwordResetRequest,
     name='password_reset'),

    path('password-reset/verify/',user_views.passwordVerifyEmail,
        name='password_reset_done'),

    path('password-reset/new-password/',user_views.passwordResetConfirm,
        name='password_reset_confirm'),

    path('password-reset/resend/',user_views.resendPasswordCode,
        name='password_reset_resend'),

    path('password-reset/complete/',auth_views.PasswordResetCompleteView.as_view(
         template_name='accounts/password_reset_complete.html'),
        name='password_reset_complete'),
    # This section defines the URL patterns for user account settings, including account settings page, account deletion, facility detail view, checkout process, booking management (viewing bookings, booking confirmation, and canceling bookings), and facility search functionality.
    path('settings/', user_views.accountSettings, name='settings'),
    path('settings/delete/', user_views.deleteAccount, name='delete_account'),
    path("facilities/<int:pk>/", facility_views.facility_detail, name="facility_detail"),
    path("checkout/", facility_views.checkout, name="checkout"),
    path("book/", facility_views.book_slot, name="book_slot"),
    path("bookings/", facility_views.my_bookings, name="my_bookings"),
    path("bookings/<int:pk>/confirmation/", facility_views.booking_confirmation, name="booking_confirmation"),
    path("bookings/<int:pk>/cancel/", facility_views.cancel_booking, name="cancel_booking"),
    path("search/", facility_views.facility_search, name="facility_search"),
    path("lessons/", facility_views.instructor_list, name="lessons"),
path("lessons/<int:pk>/", facility_views.instructor_detail, name="lesson_detail"),
]
# This section checks if the project is in DEBUG mode. If it is, it appends additional URL patterns to serve media files during development. The static() function is used to generate the appropriate URL patterns for serving media files based on the MEDIA_URL and MEDIA_ROOT settings defined in the project's settings.py file.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
