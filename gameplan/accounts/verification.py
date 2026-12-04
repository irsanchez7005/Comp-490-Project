"""
Module: accounts/verification.py
Programmer: Kelvin Jinn
Last Updated: 10-29-2026 
Description: Creates verification codes and emails to users for signup and password reset.
"""
import secrets
from datetime import timedelta

from django.core.mail import send_mail
from django.template.loader import render_to_string
from django.utils import timezone

from .models import VerificationCode
import math

CODE_TIME = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_CODES_PER_HOUR = 5
MAX_CODE_ATTEMPTS = 3
CODE_LOCK_SECONDS = 60

def create_code(user, channel, purpose):
    """Create a fresh 6-digit verification code for a user.

    Any earlier unused codes for the same user, channel, and purpose are 
    marked as used first, so only the newest code is valid. The new code 
    expires after CODE_TIME (10 MINS).

    Args:
        user: The User the code belongs to.
        channel: A VerificationCode.Channel value (EMAIL or PHONE)
        purpose: A VerificationCode.Purpose value (SIGNUP or PASSWORD_RESET)

    Returns:
        The saved VerificationCode instance.
    """
    active = VerificationCode.objects.filter(user=user, channel=channel, purpose=purpose, used=False)
    previous = active.order_by("-id").first()

    carried = previous.attempts if previous and not previous.is_expired() else 0
    active.update(used=True)

    code = f"{secrets.randbelow(1_000_000):06d}"
    return VerificationCode.objects.create(
        user=user,
        channel=channel,
        purpose=purpose,
        code=code,
        expires_at=timezone.now()+CODE_TIME,
        attempts=carried,
    )

def seconds_until_can_send(user,purpose):
    """Seconds before another code may be sent (0 = send now)"""
    now = timezone.now()
    codes = VerificationCode.objects.filter(
        user=user,
        purpose=purpose
    )
    latest = codes.order_by("-expires_at").first()
    if latest:
        wait = (latest.expires_at - CODE_TIME + RESEND_COOLDOWN - now).total_seconds()
        if wait > 0:
            return math.ceil(wait)
    sent_last_hour = codes.filter(expires_at__gt=now - timedelta(hours=1) + CODE_TIME)
    if sent_last_hour.count() >= MAX_CODES_PER_HOUR:
        oldest = sent_last_hour.order_by("expires_at").first()
        return math.ceil((oldest.expires_at - CODE_TIME + timedelta(hours=1) -now).total_seconds())
    return 0

def send_email_code(user):
    """Send a Verification Code to User's Email

    Purpose: Signup 
    """
    verification = create_code(user, VerificationCode.Channel.EMAIL, VerificationCode.Purpose.SIGNUP)
    body=render_to_string(
        "emails/verification_code.txt",
        {"user": user, "code": verification.code, "minutes":10},
    )
    send_mail("Your Verification Code", body, None, [user.email])

def send_password_reset_code(user):
    """Send a Verification Code to User's Email

    Purpose: Reset Password
    """
    verification = create_code(user, VerificationCode.Channel.EMAIL, VerificationCode.Purpose.PASSWORD_RESET)
    body=render_to_string(
        "emails/password_reset.txt",
        {"user": user, "code": verification.code, "minutes":10},
    )
    send_mail("Your Password-Reset Verification Code", body, None, [user.email])

def send_email_change_code(user, new_email):
    verification = create_code(user, VerificationCode.Channel.EMAIL, VerificationCode.Purpose.EMAIL_CHANGE)
    body = render_to_string("emails/verification_code.txt",
                            {"user": user, "code": verification.code, "minutes": 10})
    send_mail("Confirm your new email", body, None, [new_email])

def checkCode(user, purpose, entered):
    """Return (ok, error_message, lock_seconds) for one guess."""
    lock = codeLockSeconds(user, purpose)
    if lock:
        return False, None, lock
    verification = (VerificationCode.objects
                  .filter(user=user, channel=VerificationCode.Channel.EMAIL, purpose=purpose,used=False)
                  .order_by("-id").first()) if user else None

    if verification is None or verification.is_expired():
        return False, "That code is invalid or has expired.", 0
    if not secrets.compare_digest(entered, verification.code):
        verification.attempts += 1
        if verification.attempts >= MAX_CODE_ATTEMPTS:
            verification.attempts =0
            verification.locked_until = timezone.now() + timedelta(seconds=CODE_LOCK_SECONDS)
            verification.save(update_fields=["attempts", "locked_until"])
            return False, None, CODE_LOCK_SECONDS
        verification.save(update_fields=["attempts"])
        return False, "That code is invalid or has expired.",0
    verification.used = True
    verification.save(update_fields=["used"])
    return True, None, 0

def codeLockSeconds(user, purpose):
    """Return how many seconds are left before ``user`` can try a code again (0 = not locked).

    Checks every code for this purpose, not just the newest one, so
    requesting a new code with "Resend" doesn't skip the wait.
    """
    if user is None:
        return 0
    now = timezone.now()
    locked = (
        VerificationCode.objects
        .filter(user=user, purpose=purpose, locked_until__gt=now)
        .order_by("-locked_until")
        .first()
    )
    if locked is None:
        return 0
    return math.ceil((locked.locked_until - now).total_seconds())
