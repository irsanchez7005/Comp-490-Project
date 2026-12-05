from zoneinfo import ZoneInfo

from django.utils import timezone


TEE_TIME_ZONE = ZoneInfo("America/Los_Angeles")


def tee_time_now():
    """Return the current time in the zone used by stored slot dates and times."""
    return timezone.localtime(timezone=TEE_TIME_ZONE)
