from django.core.management.base import BaseCommand
from django.db import transaction
from django.db.models import Q

from facility.models import Facility


COURSES = [
    {
        "names": ["The Riviera Country", "The Riviera Country Club"], "city": "Pacific Palisades", "zip": "90272",
        "fields": {
            "official_name": "The Riviera Country Club", "street_address": "1250 Capri Drive",
            "course_type": "Private golf club",
            "description": "George C. Thomas designed Riviera's 18-hole course in Pacific Palisades. It opened in 1927 and has hosted the U.S. Open and PGA Championship.",
            "phone": "(310) 454-6591", "website": "https://www.therivieracountryclub.com/golf-club",
            "amenities": "Driving range\nPutting green\nClubhouse\nTennis courts",
        },
        # USGA course 2391, men's black tees.
        "layouts": [{"name": "Black tees (men)", "holes": 18, "par": 71, "yardage": 7400, "course_rating": "76.3", "slope": 144}],
    },
    {
        "names": ["Knollwood Golf", "Knollwood Country Club"], "city": "Granada Hills", "zip": "91344",
        "fields": {
            "official_name": "Knollwood Country Club", "street_address": "12040 Balboa Blvd",
            "course_type": "Public golf course",
            "description": "William F. Bell routed Knollwood through the hills of Granada Hills. Pine and eucalyptus trees line the fairways, and elevation changes shape the approaches.",
            "phone": "(818) 363-8161", "website": "https://www.knollwoodgc.com/golf-tee-times/",
            "scorecard_url": "https://www.knollwoodgc.com/golf-tee-times/view-scorecard/",
            "amenities": "Driving range\nPutting greens\nShort-game practice area\nCart rentals\nPro shop\nRestaurant",
        },
        "layouts": [{"name": "Championship course", "holes": 18, "par": 72, "yardage": 6385, "course_rating": "70.8", "slope": 124}],
    },
    {
        "names": ["El Cariso Golf", "El Cariso Golf Course"], "city": "Sylmar", "zip": "91342",
        "fields": {
            "official_name": "El Cariso Golf Course", "street_address": "13100 Eldridge Avenue",
            "course_type": "Executive golf course",
            "description": "This mid-length course near Mission College in Sylmar plays around lakes with views of the mountains. Golfers can practice their short game on the chipping and putting greens.",
            "phone": "(818) 367-6157", "website": "https://www.playelcariso.com/",
            "amenities": "Lighted driving range\nPutting green\nChipping green\nCart rentals\nClub rentals\nPro shop\nSnack bar",
        },
        "layouts": [{"name": "Executive course", "holes": 18, "par": 62, "yardage": 4493}],
    },
    {
        "names": ["Hansen Dam Golf", "Hansen Dam Golf Course"], "city": "Pacoima", "zip": "91331",
        "legacy_street": "10400",
        "fields": {
            "official_name": "Hansen Dam Golf Course", "street_address": "10400 Glenoaks Blvd",
            "course_type": "Municipal golf",
            "description": "Hansen Dam plays across the face of the dam in Pacoima. The back nine brings more trees and elevation changes, and the driving range has both grass and mat tees.",
            "phone": "(818) 899-2200", "website": "https://golf.lacity.gov/course_hansen_dam/",
            "amenities": "Lighted driving range\nPutting greens\nChipping greens\nElectric cart rentals\nHand cart rentals\nClub rentals\nRestaurant",
        },
        "layouts": [{"name": "Black tees", "holes": 18, "par": 72, "yardage": 6801, "course_rating": "72.1", "slope": 124}],
    },
    {
        "names": ["Sand Canyon Club", "Sand Canyon Country Club"], "city": "Santa Clarita", "zip": "91387",
        "fields": {
            "official_name": "Sand Canyon Country Club", "street_address": "27734 Sand Canyon Road",
            "course_type": "Public golf course",
            "description": "At the edge of the Angeles National Forest, the former Robinson Ranch has three distinct nine-hole courses. Each set of statistics below is for the black tees on that nine.",
            "phone": "(661) 252-8484", "website": "https://www.sandcanyoncc.com/",
            "amenities": "Shaded driving range\nPutting green\nGolf carts\nPro shop\nCafe",
        },
        "layouts": [
            {"name": "Valley (black tees)", "holes": 9, "par": 36, "yardage": 3374},
            {"name": "Desert (black tees)", "holes": 9, "par": 36, "yardage": 3529},
            {"name": "Mountain (black tees)", "holes": 9, "par": 35, "yardage": 3211},
        ],
    },
    {
        "names": ["Four Wood Golf Club", "Four Wood Golf"], "city": "Santa Monica", "zip": "90405",
        "fields": {
            "official_name": "Four Wood Golf", "street_address": "828 Pico Blvd",
            "course_type": "Indoor simulator club",
            "description": "Four Wood's indoor bays use Uneekor launch monitors to track each shot. Golfers can practice, take a lesson or choose a virtual course to play in Santa Monica.",
            "phone": "(310) 987-2100", "website": "https://www.fourwoodgolf.com/",
            "amenities": "Simulator bays\nClub rentals\nGolf lessons\nLounge\nDining",
        },
    },
    {
        "names": ["Van Nuys", "Van Nuys Golf Club", "Van Nuys Golf Course"],
        "city": "Van Nuys", "zip": "91406",
        "fields": {
            "official_name": "Van Nuys Golf Club", "street_address": "6550 Odessa Ave", "course_type": "Par-3 & executive golf",
            "description": "Just south of Van Nuys Airport, the par-3 course gives golfers 18 holes to work on their short game. The separate nine-hole executive layout offers a shorter round. Both courses and the driving range are lit for evening play.",
            "amenities": "Lighted courses\nLighted driving range\nIndoor simulators\nPro shop\nVantee Cafe",
            "phone": "(213) 604-4726", "website": "https://www.vannuysgolfclub.com/",
            "scorecard_url": "https://www.vannuysgolfclub.com/greenfeesandscorecard",
            "photo": "Van_Nuys.jpg",
        },
        "layouts": [
            {"name": "Par-3 course", "holes": 18, "par": 54, "yardage": 2143},
            {"name": "Executive course", "holes": 9, "par": 30, "yardage": 1569, "course_rating": "56.4", "slope": 81},
        ],
        "photos": [
            ("gallery-1.jpg", "Golfer on a sunlit fairway", "079c2b_163ddade228a4bc6a39ed31ba6c8d3fe~mv2.jpg"),
            ("gallery-2.jpg", "Van Nuys Golf Club ball on the grass", "079c2b_d56da245e98847f1b3ca24642cb3b85d~mv2.jpg"),
            ("gallery-3.jpg", "Teeing up in an indoor simulator", "079c2b_26f3d414ec6a4a898ca6f180e983ffa6~mv2.jpg"),
        ],
    },
    {
        "names": ["Woodley Lakes", "Woodley Lakes Golf", "Woodley Lakes Golf Course"],
        "city": "Van Nuys", "zip": "91406",
        "fields": {
            "official_name": "Woodley Lakes Golf Course", "street_address": "6331 Woodley Ave", "course_type": "Municipal golf",
            "description": "Broad fairways and generous greens give players room off the tee at Woodley Lakes. Water hazards come into play across the course.",
            "amenities": "Lighted grass driving range\nPutting greens\nChipping greens\nCart rentals\nClub rentals",
            "phone": "(818) 780-6886", "website": "https://golf.lacity.gov/course_woodley_lakes/",
            "photo": "woodleygolf.jpg",
        },
        "layouts": [{"name": "Black tees", "holes": 18, "par": 72, "yardage": 6816, "course_rating": "71.8", "slope": 120}],
    },
    {
        "names": ["Encino", "Encino Golf Course"], "city": "Encino", "zip": "91436",
        "fields": {
            "official_name": "Encino Golf Course", "street_address": "16821 Burbank Blvd", "course_type": "Municipal golf",
            "description": "Encino pairs wide fairways with large greens and shares its practice facilities with neighboring Balboa.",
            "amenities": "Lighted driving range\nPutting greens\nCart rentals\nClub rentals\nRestaurant",
            "phone": "(818) 995-1170", "website": "https://golf.lacity.gov/course_encino/",
            "photo": "encino.webp",
        },
        "layouts": [{"name": "Black tees", "holes": 18, "par": 72, "yardage": 7023, "course_rating": "71.8", "slope": 118}],
    },
    {
        "legacy_street": "4730 Crystal Springs Drive",
        "names": ["Griffith Park", "Griffith Park Golf"], "city": "Los Angeles", "zip": "90027",
        "fields": {
            "street_address": "5500 Griffith Park Dr", "course_type": "Municipal golf",
            "description": "Harding and Wilson share practice facilities in Griffith Park. Each offers a full 18-hole round.",
            "phone": "(323) 663-2555", "website": "https://golf.lacity.gov/course_harding/", "photo": "griffith.webp",
            "amenities": "Lighted driving range\nPutting greens\nCart rentals\nClub rentals\nPro shop\nRestaurant",
        },
        "layouts": [
            {"name": "Harding", "holes": 18, "par": 72, "yardage": 6714, "course_rating": "71.4", "slope": 121},
            {"name": "Wilson", "holes": 18, "par": 72, "yardage": 7002, "course_rating": "73.0", "slope": 126},
        ],
    },
    {
        "names": ["Rancho Park", "Rancho Park Golf", "Rancho Park Golf Course"],
        "city": "Los Angeles", "zip": "90064",
        "fields": {
            "official_name": "Rancho Park Golf Course", "street_address": "10460 W. Pico Blvd", "course_type": "Municipal golf",
            "description": "Rolling fairways and small greens reward precise approaches at Rancho Park, a former Los Angeles Open host.",
            "amenities": "Lighted driving range\nPutting greens\nClub rentals\nCart rentals\nCoffee shop",
            "phone": "(310) 838-7373", "website": "https://golf.lacity.gov/course_rancho_park/",
            "photo": "ranchogolf.jpg",
        },
        "layouts": [{"name": "Black tees", "holes": 18, "par": 71, "yardage": 6839, "course_rating": "72.8", "slope": 130}],
    },
]


def fill_missing(record, values):
    updates = []
    for field, value in values.items():
        if getattr(record, field) in (None, ""):
            setattr(record, field, value)
            updates.append(field)
    if updates:
        record.save(update_fields=updates)
    return len(updates)


class Command(BaseCommand):
    help = "Fill missing course details on existing listings matched by name and location."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    @transaction.atomic
    def handle(self, *args, **options):
        for course in COURSES:
            names = Q()
            for name in course["names"]:
                names |= Q(facility_name__iexact=name)
            location = Q(zip_code__startswith=course["zip"]) | Q(city__iexact=course["city"], zip_code="")
            location |= Q(city__iexact=course["city"], street_address__iexact=course["fields"]["street_address"])
            matches = list(Facility.objects.select_for_update().filter(names, location, sport_type__iexact="golf")[:2])
            if len(matches) != 1:
                self.stdout.write(f"Skipped {course['names'][0]}: {len(matches)} matching listings.")
                continue
            facility = matches[0]
            fields = {"state": "CA", "city": course["city"], "zip_code": course["zip"], **course["fields"]}
            if facility.street_address == course.get("legacy_street") or (
                facility.zip_code and facility.zip_code[:5] != course["zip"]
            ):
                fields["visitor_address"] = f"{fields['street_address']}, {course['city']}, CA {course['zip']}"
            updates = fill_missing(facility, fields)
            added = 0
            for layout in course.get("layouts", []):
                row, created = facility.layouts.get_or_create(name=layout["name"], defaults=layout)
                if not created:
                    updates += fill_missing(row, layout)
                added += created
            for position, (filename, caption, original) in enumerate(course.get("photos", [])):
                _, created = facility.photos.get_or_create(filename=f"van-nuys/{filename}", defaults={
                    "caption": caption,
                    "source_url": f"https://static.wixstatic.com/media/{original}",
                    "position": position,
                })
                added += created
            self.stdout.write(f"{facility}: {updates} blank fields filled, {added} layouts/photos added.")
        if options["dry_run"]:
            transaction.set_rollback(True)
            self.stdout.write("Dry run complete. Changes rolled back.")
