"""
Module: accounts/views.py
Programmer: Kelvin Jinn
Contributors: Matthew Messiha, Sumchhay Cheap
Last Updated: 11-02-2026
Description: Handles account pages: signup, email verification, email login,
        profile and edit profile, account settings, delete account, and password reset.
        Limits wrong verification code guesses to 3, then locks for 1 minute.
"""
import secrets
import time
from datetime import timedelta
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from facility.models import Booking, Facility
from facility.tee_times import tee_time_now
from .forms import AccountRegisterForm
from django.contrib.auth.decorators import login_required
from .verification import send_email_code, send_password_reset_code,seconds_until_can_send, codeLockSeconds, MAX_CODE_ATTEMPTS, CODE_LOCK_SECONDS
from .models import User, VerificationCode, Profile
from .forms import VerifyCodeForm, EmailLoginForm, ProfileForm, ProfilePhotoForm, PasswordResetRequestForm, UserNameForm,EmailForm,ConfirmPasswordForm
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST
from django.views.decorators.cache import never_cache
from django.contrib.auth.views import LoginView
from django.contrib.auth.forms import SetPasswordForm
from django.db import transaction
from django.db.models import Q
from notifications.services import (
    notify_email_verified, notify_password_updated, notify_account_updated,
)
from django.core.mail import send_mail

def home(request):
    return render(request, 'accounts/home.html')

def facility_list(request):
    facilities = Facility.objects.all()
    return render(request, "courses/courses-page.html", {"facilities": facilities})

def createAccount(request):
    if request.method == "POST":
        form = AccountRegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.is_active=False
            user.save()
            send_email_code(user)
            request.session['pending_user_id'] = user.pk
            return redirect('verifyEmail')        
    else:
        form = AccountRegisterForm()
    return render(request, 'accounts/register.html', {'form': form})

def verifyEmail(request):
    user_id = request.session.get("pending_user_id")
    if user_id is None:
        return redirect("createAccount")
    user =get_object_or_404(User, pk=user_id)
    lock_seconds = codeLockSeconds(user, VerificationCode.Purpose.SIGNUP)

    if request.method == "POST":
        form = VerifyCodeForm(request.POST)
        if lock_seconds:
            pass  # still locked: ignore the guess, the template shows the countdown
        elif form.is_valid():
            verification = (
                VerificationCode.objects
                .filter(user=user, channel=VerificationCode.Channel.EMAIL, purpose=VerificationCode.Purpose.SIGNUP, used=False)
                .order_by("-id")
                .first()
            )
            entered = form.cleaned_data['code']

            if verification is None or verification.is_expired():
                form.add_error("code", "That code is invalid or has expired.")
            elif not secrets.compare_digest(entered, verification.code):
                verification.attempts+=1
                if verification.attempts >= MAX_CODE_ATTEMPTS:
                    #lock for a minute, then allow 
                    verification.attempts =0
                    verification.locked_until = timezone.now() + timedelta(seconds=CODE_LOCK_SECONDS)
                    lock_seconds= CODE_LOCK_SECONDS
                else:
                    form.add_error("code", "That code is invalid or has expired.")
                verification.save(update_fields=["attempts", "locked_until"])
            else:
                with transaction.atomic():
                    verification.used = True
                    verification.save(update_fields=['used'])
                    user.is_active = True
                    user.email_verified = True
                    user.save(update_fields=['is_active', 'email_verified'])
                    notify_email_verified(user)
                del request.session['pending_user_id']
                messages.success(request, "Email verified! You can now log in.")
                return redirect("login")
    else:
        form = VerifyCodeForm()

    return render(request, "accounts/verify_email.html", {"form": form, "email": user.email, "lock_seconds": lock_seconds})

class EmailLoginView(LoginView):
    template_name='accounts/login.html'
    authentication_form=EmailLoginForm

    def form_invalid(self, form):
        user =getattr(form, 'unverified_user', None)
        if user:
            if not seconds_until_can_send(user, VerificationCode.Purpose.SIGNUP):  
                send_email_code(user)
            self.request.session['pending_user_id'] = user.pk
            messages.info(self.request, "Please verify your email. Check your inbox for your code.")
            return redirect('verifyEmail')
        return super().form_invalid(form)

@require_POST
def resendCode(request):
    user_id = request.session.get("pending_user_id")
    if user_id is None:
        return redirect("createAccount")
    user = get_object_or_404(User, pk=user_id)
    wait = seconds_until_can_send(user, VerificationCode.Purpose.SIGNUP)
    if wait:
        messages.error(request, f"Please wait {wait} seconds before requesting another code.")
    else:
        send_email_code(user)
        messages.info(request, "A new code has been sent.")
    return redirect("verifyEmail")

@login_required
@never_cache
def my_gameplan(request):
    now = tee_time_now()
    bookings = (
        request.user.bookings.filter(status=Booking.Status.CONFIRMED, slot__instructor__isnull=True)
        .filter(Q(slot__date__gt=now.date()) | Q(slot__date=now.date(), slot__start_time__gt=now.time()))
        .select_related("slot__facility")
        .order_by("slot__date", "slot__start_time", "pk")
    )
    return render(request, "accounts/my_gameplan/dashboard.html", {
        "upcoming_count": bookings.count(),
        "upcoming_bookings": bookings[:5],
    })


@login_required
def accountProfile(request):
    """The profile page. It also holds the "Edit profile" popup (form), opened by the Edit Profile button,
    or straight away when the address ends in ?edit=1."""
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    return render(request, "accounts/profile.html", {
        "profile": profile_obj,
        "form": ProfileForm(instance=profile_obj),
        "open_edit": request.GET.get("edit") == "1",
    })

@login_required
def editProfile(request):
    """Save the "Edit profile" popup on the profile page.

    There is no separate edit page any more: a GET goes to the profile with the popup open. If the form has
    errors, the profile page is shown again with the popup open and the errors in it.
    """
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    if request.method != "POST":
        return redirect(f"{reverse('profile')}?edit=1")
    form = ProfileForm(request.POST, instance=profile_obj)  # text fields only; photos go through updateProfilePhoto
    if form.is_valid():
        form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile")
    # A failed ModelForm has already copied the rejected values onto profile_obj, so show the page
    # itself from a fresh copy of the saved profile; only the popup shows what was typed.
    return render(request, "accounts/profile.html", {
        "profile": Profile.objects.get(pk=profile_obj.pk),
        "form": form,
        "open_edit": True,
    })

@login_required
@require_POST
def updateProfilePhoto(request):
    """Change or remove the profile picture / cover photo (the photo menu in the Edit profile popup).

    Send one photo at a time: a new file (``avatar`` or ``cover_image``) or ``<name>-clear=on`` to remove it.
    profile_photos.js calls this with fetch and gets JSON back (the new photo URLs, or an error), so the page
    updates without reloading. A normal form post is redirected back to the profile.
    The photo file that was replaced or removed is deleted, so old uploads don't pile up in media/.
    """
    profile_obj, _ = Profile.objects.get_or_create(user=request.user)
    # Note the current files now: validating the form already changes profile_obj's fields.
    previous_files = {name: getattr(profile_obj, name).name for name in ("avatar", "cover_image")}
    form = ProfilePhotoForm(request.POST, request.FILES, instance=profile_obj)
    wants_json = "application/json" in request.headers.get("Accept", "")
    if form.is_valid():
        profile_obj = form.save()
        for name, old_file in previous_files.items():
            field_file = getattr(profile_obj, name)
            if old_file and old_file != field_file.name:
                field_file.storage.delete(old_file)
        if wants_json:
            return JsonResponse({
                "avatar_url": profile_obj.avatar.url if profile_obj.avatar else None,
                "cover_url": profile_obj.cover_image.url if profile_obj.cover_image else None,
            })
        messages.success(request, "Photo updated.")
        return redirect("profile")
    error = next(iter(form.errors.values()))[0]
    if wants_json:
        return JsonResponse({"error": error}, status=400)
    messages.error(request, error)
    return redirect("profile")

PASSWORD_VERIFY_SECONDS=300

@login_required
def accountSettings(request):
    user = request.user
    username_form = UserNameForm(instance=user, initial={"username": ""})
    email_form = EmailForm(instance=user, initial={"email": ""})
    confirm_form = ConfirmPasswordForm(user)
    new_password_form = SetPasswordForm(user)
    open_dialog = None
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "username":
            previous_username = user.username
            username_form = UserNameForm(request.POST, instance=User.objects.get(pk=user.pk))
            if username_form.is_valid():
                with transaction.atomic():
                    updated = username_form.save()
                    changed = updated.username != previous_username
                    if changed:
                        notify_account_updated(user)
                if changed:
                    send_mail(
                        "Your GamePlan username has changed",
                        f"Your username was changed to {updated.username}.\n"
                        "If you didn't do this, contact support right away.",
                        None, [updated.email], fail_silently=True,
                    )
                messages.success(request, "Username updated.")
                return redirect("settings")
            open_dialog = "username-dialog"        

        elif action == "email":
            previous_email = user.email
            email_form = EmailForm(request.POST, instance=User.objects.get(pk=user.pk))
            if email_form.is_valid():
                with transaction.atomic():
                    updated = email_form.save()
                    changed = updated.email != previous_email
                    if changed:
                        notify_account_updated(updated)
                if changed:
                    send_mail(
                        "Your GamePlan email was changed", 
                        f"The email on your account was changed to {updated.email}.\n"
                        "If you didn't do this, contact support right away.",
                        None, [previous_email], fail_silently=True,
                    )
                messages.success(request, "Email updated.")
                return redirect("settings")
            open_dialog = "email-dialog"

        elif action == "verify_password":
            confirm_form = ConfirmPasswordForm(user, request.POST)
            if confirm_form.is_valid():
                request.session["pw_verified_at"] = time.time()
                open_dialog = "new-password-dialog"
            else:
                open_dialog = "password-dialog"

        elif action == "set_password":
            verified_at = request.session.get("pw_verified_at")
            if verified_at is None or time.time() - verified_at > PASSWORD_VERIFY_SECONDS:
                request.session.pop("pw_verified_at", None)
                messages.error(request, "Please confirm your current password again.")
                return redirect("settings")
            new_password_form = SetPasswordForm(user, request.POST)
            if new_password_form.is_valid():
                with transaction.atomic():
                    user = new_password_form.save()
                    notify_password_updated(user)
                update_session_auth_hash(request, user)
                request.session.pop("pw_verified_at", None)
                messages.success(request, "Password Changed.")
                return redirect("settings")
            open_dialog = "new-password-dialog"
    return render(request, "accounts/account_settings.html", {
        "username_form": username_form,
        "email_form": email_form,
        "confirm_form": confirm_form,
        "new_password_form": new_password_form,
        "open_dialog": open_dialog,
    })

@login_required
def deleteAccount(request):
    if request.method == "POST":
        form = ConfirmPasswordForm(request.user, request.POST)
        if form.is_valid():
            user = request.user
            logout(request)
            messages.success(request,"Account deleted.")
            user.delete()
            return redirect('home')
    else:
        form = ConfirmPasswordForm(request.user)
    return render(request, "accounts/delete_confirm.html", {"form": form})

def passwordVerifyEmail(request):
    email = request.session.get("reset_email") 
    if email is None:
        messages.error(request, "Please enter your email.")
        return redirect("password_reset")
    user =User.objects.filter(email=email).first()
    lock_seconds = codeLockSeconds(user, VerificationCode.Purpose.PASSWORD_RESET)

    if request.method == "POST":
        form = VerifyCodeForm(request.POST)
        if lock_seconds:
            pass  # still locked: ignore the guess, the template shows the countdown
        elif form.is_valid():
            verification = (
                VerificationCode.objects
                .filter(user=user, channel=VerificationCode.Channel.EMAIL, purpose=VerificationCode.Purpose.PASSWORD_RESET, used=False)
                .order_by("-id")
                .first()
            ) if user else None
            entered = form.cleaned_data['code']

            if verification is None or verification.is_expired():
                form.add_error("code", "That code is invalid or has expired.")
            elif not secrets.compare_digest(entered, verification.code):
                verification.attempts += 1
                if verification.attempts >= MAX_CODE_ATTEMPTS:
                    # lock for a minute, then allow another round of guesses
                    verification.attempts = 0
                    verification.locked_until = timezone.now() + timedelta(seconds=CODE_LOCK_SECONDS)
                    lock_seconds = CODE_LOCK_SECONDS
                else:
                    form.add_error("code", "That code is invalid or has expired.")
                verification.save(update_fields=["attempts", "locked_until"])
            else:
                verification.used = True
                verification.save(update_fields=['used'])
                messages.success(request, "Code verified! Choose a new password.")
                request.session['reset_user_id'] = user.pk
                request.session['reset_verified'] =True
                return redirect("password_reset_confirm")
    else:
        form = VerifyCodeForm()

    return render(request, "accounts/password_reset_sent.html", {
        "form": form,
        "email": email,
        "lock_seconds": lock_seconds,
    })

def passwordResetRequest(request):
    if request.method == "POST":
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].strip().lower()
            user = User.objects.filter(email=email).first()
            if user is not None and not seconds_until_can_send(user, VerificationCode.Purpose.PASSWORD_RESET):
                send_password_reset_code(user)
            request.session['reset_email']=email
            return redirect("password_reset_done")
    else:
        form=PasswordResetRequestForm()
    return render(request, "accounts/password_reset.html", {"form": form})

@require_POST
def resendPasswordCode(request):
    email = request.session.get("reset_email")
    if email is None:
        messages.error(request,"Email is empty. Enter your email to get the code.")
        return redirect("password_reset")
    user = User.objects.filter(email=email).first()
    messages.info(request, "If that account exists, a new code has been sent.")
    if user and not seconds_until_can_send(user, VerificationCode.Purpose.PASSWORD_RESET):
        send_password_reset_code(user)
    return redirect("password_reset_done")

def passwordResetConfirm(request):
    if not request.session.get("reset_verified"):
        return redirect("password_reset")
    user = get_object_or_404(User, pk=request.session['reset_user_id'])

    if request.method == "POST":
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            with transaction.atomic():
                form.save()
                notify_password_updated(user)
            request.session.pop("reset_email", None)
            request.session.pop("reset_user_id", None)
            request.session.pop("reset_verified", None)
            return redirect("password_reset_complete")
    else:
        form = SetPasswordForm(user)
    return render(request, "accounts/password_reset_confirm.html", {"form": form})
            
