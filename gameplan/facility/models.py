from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

#This is for facilities, sport, reviews
# Create your models here.
class Facility(models.Model):
    facility_Id=models.BigAutoField(primary_key=True)
    facility_name=models.CharField(max_length=20)
    street_address=models.CharField(max_length=200)
    city=models.CharField(max_length=50)
    zip_code=models.CharField(max_length=10)
    sport_type=models.CharField(max_length=20)
    rating=models.FloatField(null=True,blank=True)
    photo=models.CharField(max_length=100,blank=True,help_text='File name in static/images/courses/, e.g. "Van_Nuys.webp"')

    official_name = models.CharField(max_length=120, blank=True)
    visitor_address = models.CharField(max_length=250, blank=True, help_text="Use when the course entrance differs from the listing address.")
    description = models.TextField(blank=True)
    state = models.CharField(max_length=30, blank=True)
    course_type = models.CharField(max_length=80, blank=True)
    amenities = models.TextField(blank=True, help_text="One verified amenity per line.")
    phone = models.CharField(max_length=30, blank=True)
    website = models.URLField(blank=True)
    scorecard_url = models.URLField(blank=True)

    @property
    def display_name(self):
        return self.official_name or self.facility_name

    @property
    def cover_photo(self):
        if self.photo == "Van_Nuys.webp":
            return "Van_Nuys.jpg"
        return self.photo

    @property
    def full_address(self):
        if self.visitor_address:
            return self.visitor_address
        locality = " ".join(filter(None, [self.state, self.zip_code]))
        return ", ".join(filter(None, [self.street_address, self.city, locality]))

    def __str__(self):
        """Return the facility name."""
        return self.facility_name


class FacilityLayout(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="layouts")
    name = models.CharField(max_length=100)
    holes = models.PositiveSmallIntegerField(null=True, blank=True)
    par = models.PositiveSmallIntegerField(null=True, blank=True)
    yardage = models.PositiveSmallIntegerField(null=True, blank=True)
    course_rating = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    slope = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["pk"]
        constraints = [models.UniqueConstraint(fields=["facility", "name"], name="unique_facility_layout")]

    def __str__(self):
        return self.name


class FacilityPhoto(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="courses/", blank=True)
    filename = models.CharField(max_length=150, blank=True, help_text="Path inside static/images/courses/.")
    caption = models.CharField(max_length=150, blank=True)
    source_url = models.URLField(blank=True)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position", "pk"]
        constraints = [models.UniqueConstraint(fields=["facility", "filename"], condition=~models.Q(filename=""), name="unique_facility_photo")]

    def clean(self):
        if not self.image and not self.filename:
            raise ValidationError("Upload a photo or enter a static image path.")

    def __str__(self):
        return self.caption or self.filename or self.image.name


class Sport(models.Model):
    #Facility can potentially have many sports
    sport_Id=models.BigAutoField(primary_key=True)
    name=models.CharField(max_length=50)
    max_number_of_players=models.IntegerField()
    min_number_of_players=models.IntegerField()
    facility=models.ForeignKey(Facility,on_delete=models.CASCADE,related_name="sports")

    def __str__(self):
        """Return the sport's name."""
        return self.name


class Instructor(models.Model):
    #Facility is foreign key
    facility=models.ForeignKey(Facility,on_delete=models.CASCADE,related_name="instructors")
    first_name=models.CharField(max_length=50)
    last_name=models.CharField(max_length=50)
    email=models.EmailField()
    location=models.CharField(max_length=255)
    lesson_type=models.CharField(max_length=100)

    hourly_price=models.DecimalField(max_digits=8,decimal_places=2)
    rating=models.DecimalField(max_digits=3,decimal_places=2,default=0)
    contact_phone=models.CharField(max_length=20)

    def __str__(self):
        """Return the instructor's full name."""
        return f"{self.first_name} {self.last_name}"


class Session(models.Model):
    facility=models.ForeignKey(Facility,on_delete=models.CASCADE,related_name="sessions")
    user=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE,related_name="sessions")
    instructor=models.ForeignKey(Instructor,on_delete=models.SET_NULL, null=True,blank=True,related_name="sessions")

    #participants
    number_of_players=models.IntegerField()
    start_time=models.DateTimeField()
    end_time=models.DateTimeField()

    def __str__(self):
        """Return the session id and facility name."""
        return f"Session {self.id} at {self.facility.facility_name}"


class TimeSlot(models.Model):
    facility = models.ForeignKey(Facility, on_delete=models.CASCADE, related_name="slots")
    instructor = models.ForeignKey(
                Instructor, on_delete=models.CASCADE, null=True, blank=True, related_name="slots"

    )
    date = models.DateField()
    start_time = models.TimeField()
    price_per_player = models.DecimalField(max_digits=6, decimal_places=2)
    holes = models.PositiveSmallIntegerField(
        choices=[(9, "9 holes"), (18, "18 holes")], null=True, blank=True
    )
    max_players = models.PositiveSmallIntegerField(default=4)

    class Meta:
        ordering = ["date", "start_time"]
        constraints = [
            models.UniqueConstraint(
                fields=["facility", "date", "start_time"], name="unique_slot"
            )
        ]

    def __str__(self):
        """Return the facility name with the date and start time."""
        return f"{self.facility.facility_name} — {self.date} {self.start_time}"



class Booking(models.Model):
    class Status(models.TextChoices):
        CONFIRMED = "confirmed", "Confirmed"
        CANCELLED = "cancelled", "Cancelled"

    slot = models.ForeignKey(TimeSlot, on_delete=models.CASCADE, related_name="bookings")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings"
    )
    num_players = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.CONFIRMED
    )
    created_at = models.DateTimeField(auto_now_add=True)
    subtotal = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    tax = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    total = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    card_last4 = models.CharField(max_length=4, null=True, blank=True)

    def __str__(self):
        """Return the user and the slot they booked."""
        return f"{self.user} — {self.slot}"


