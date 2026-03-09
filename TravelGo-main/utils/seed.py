"""Database Seed Script — Generate Sample Travel Data"""
import random
from datetime import datetime, timedelta
from models.db import get_db
from models.listing import Listing
from models.user import User
from models.extras import Coupon, Blog


def seed_all():
    """Seed all sample data into DynamoDB."""
    print("🌱 Seeding TravelGo database...")
    db = get_db()

    # Clear existing data
    for entity in [
        'users',
        'travel_listings',
        'bookings',
        'transactions',
        'seat_locks',
        'coupons',
        'wishlists',
        'reviews',
        'blogs',
        'notifications',
        'payment_otps',
        'price_alerts',
    ]:
        db.delete_many(entity, {})

    seed_admin()
    seed_flights()
    seed_hotels()
    seed_trains()
    seed_buses()
    seed_coupons()
    seed_blogs()
    print("✅ Database seeded successfully!")


def seed_admin():
    """Create default admin user."""
    try:
        User.create('Admin', 'admin@travelgo.com', 'admin123', '9999999999', 'admin')
        print("  ✓ Admin user created (admin@travelgo.com / admin123)")
    except Exception:
        print("  ⓘ Admin user already exists")

    try:
        User.create('Demo User', 'user@travelgo.com', 'user123', '8888888888', 'user')
        print("  ✓ Demo user created (user@travelgo.com / user123)")
    except Exception:
        print("  ⓘ Demo user already exists")


CITIES = ['Mumbai', 'Delhi', 'Bangalore', 'Chennai', 'Kolkata', 'Hyderabad',
          'Pune', 'Ahmedabad', 'Jaipur', 'Goa', 'Kochi', 'Lucknow',
          'Varanasi', 'Udaipur', 'Shimla', 'Manali', 'Darjeeling', 'Ooty']

AIRLINES = ['TravelGo Air', 'SkyWing Airlines', 'BlueJet Airways', 'IndiaFly',
            'AeroStar', 'CloudNine Airlines', 'SwiftAir', 'Horizon Airways']

HOTEL_NAMES = ['Grand Palace Hotel', 'Sunset Resort & Spa', 'The Royal Heritage',
               'Urban Stay Premium', 'Seaside Villa', 'Mountain View Lodge',
               'City Center Suites', 'Lakefront Resort', 'The Majestic Inn',
               'Paradise Beach Resort', 'Crown Plaza', 'The Emerald Hotel']

TRAIN_NAMES = ['Rajdhani Express', 'Shatabdi Express', 'Duronto Express',
               'Gatimaan Express', 'Tejas Express', 'Vande Bharat Express',
               'Humsafar Express', 'Jan Shatabdi Express']

BUS_OPERATORS = ['TravelGo Buses', 'RedBus Connect', 'VRL Travels', 'SRS Travels',
                 'Orange Tours', 'KPN Travels', 'Neeta Tours', 'Paulo Travels']


def seed_flights():
    """Seed flight listings."""
    print("  ✈ Seeding flights...")
    for i in range(50):
        source, dest = random.sample(CITIES, 2)
        dep_hour = random.randint(5, 22)
        duration_hrs = random.randint(1, 4)
        travel_date = (datetime.now() + timedelta(days=random.randint(1, 30))).strftime('%Y-%m-%d')
        total_seats = random.choice([120, 150, 180, 200])

        Listing.create({
            'type': 'flight',
            'name': f'{random.choice(AIRLINES)} {random.randint(100, 999)}',
            'source': source,
            'destination': dest,
            'departure_time': f'{dep_hour:02d}:{random.choice(["00", "15", "30", "45"])}',
            'arrival_time': f'{(dep_hour + duration_hrs) % 24:02d}:{random.choice(["00", "15", "30", "45"])}',
            'duration': f'{duration_hrs}h {random.choice([0, 15, 30, 45])}m',
            'travel_date': travel_date,
            'total_seats': total_seats,
            'available_seats': random.randint(5, total_seats),
            'base_price': random.randint(2000, 12000),
            'operator': random.choice(AIRLINES),
            'class_type': random.choice(['Economy', 'Business', 'First Class']),
            'amenities': random.sample(['WiFi', 'Meals', 'Entertainment', 'Power Outlet',
                                         'Extra Legroom', 'Priority Boarding'], random.randint(2, 5)),
        })


def seed_hotels():
    """Seed hotel listings."""
    print("  🏨 Seeding hotels...")
    for i in range(30):
        city = random.choice(CITIES)
        check_in = (datetime.now() + timedelta(days=random.randint(1, 30))).strftime('%Y-%m-%d')

        Listing.create({
            'type': 'hotel',
            'name': random.choice(HOTEL_NAMES) + f' {city}',
            'source': city,
            'destination': city,
            'travel_date': check_in,
            'total_seats': random.randint(20, 100),
            'available_seats': random.randint(2, 50),
            'base_price': random.randint(1500, 15000),
            'operator': random.choice(HOTEL_NAMES),
            'address': f'{random.randint(1, 500)}, Main Road, {city}',
            'amenities': random.sample(['WiFi', 'Pool', 'Gym', 'Spa', 'Restaurant',
                                         'Room Service', 'Parking', 'Bar', 'Laundry',
                                         'Airport Shuttle'], random.randint(3, 7)),
            'room_types': [
                {'name': 'Standard', 'price_multiplier': 1.0, 'description': 'Comfortable room with all basic amenities'},
                {'name': 'Deluxe', 'price_multiplier': 1.5, 'description': 'Spacious room with city view'},
                {'name': 'Suite', 'price_multiplier': 2.5, 'description': 'Luxury suite with living area'},
                {'name': 'Presidential', 'price_multiplier': 4.0, 'description': 'Premium suite with panoramic views'},
            ],
            'cancellation_policy': random.choice([
                'Free cancellation up to 24 hours before check-in',
                'Free cancellation up to 48 hours before check-in',
                'Non-refundable',
                '50% refund if cancelled 12 hours before check-in'
            ]),
            'images': [f'/static/images/hotel_{random.randint(1, 6)}.jpg' for _ in range(4)],
        })


def seed_trains():
    """Seed train listings."""
    print("  🚆 Seeding trains...")
    for i in range(30):
        source, dest = random.sample(CITIES, 2)
        dep_hour = random.randint(4, 23)
        duration_hrs = random.randint(3, 18)
        travel_date = (datetime.now() + timedelta(days=random.randint(1, 30))).strftime('%Y-%m-%d')

        Listing.create({
            'type': 'train',
            'name': random.choice(TRAIN_NAMES),
            'train_number': f'{random.randint(10000, 99999)}',
            'source': source,
            'destination': dest,
            'departure_time': f'{dep_hour:02d}:{random.choice(["00", "15", "30"])}',
            'arrival_time': f'{(dep_hour + duration_hrs) % 24:02d}:{random.choice(["00", "15", "30"])}',
            'duration': f'{duration_hrs}h {random.choice([0, 15, 30])}m',
            'travel_date': travel_date,
            'total_seats': random.choice([300, 500, 700]),
            'available_seats': random.randint(0, 200),
            'base_price': random.randint(300, 3000),
            'operator': 'Indian Railways',
            'seat_classes': [
                {'name': '1A', 'label': 'First AC', 'multiplier': 4.0, 'available': random.randint(0, 20)},
                {'name': '2A', 'label': 'Second AC', 'multiplier': 2.5, 'available': random.randint(0, 40)},
                {'name': '3A', 'label': 'Third AC', 'multiplier': 1.8, 'available': random.randint(0, 60)},
                {'name': 'SL', 'label': 'Sleeper', 'multiplier': 1.0, 'available': random.randint(0, 100)},
                {'name': 'CC', 'label': 'Chair Car', 'multiplier': 1.5, 'available': random.randint(0, 50)},
            ],
            'amenities': random.sample(['Pantry Car', 'WiFi', 'Charging Points',
                                         'Clean Toilets', 'Bedding'], random.randint(2, 4)),
        })


def seed_buses():
    """Seed bus listings."""
    print("  🚌 Seeding buses...")
    for i in range(30):
        source, dest = random.sample(CITIES, 2)
        dep_hour = random.randint(18, 23)
        duration_hrs = random.randint(4, 14)
        travel_date = (datetime.now() + timedelta(days=random.randint(1, 30))).strftime('%Y-%m-%d')

        Listing.create({
            'type': 'bus',
            'name': f'{random.choice(BUS_OPERATORS)} - {random.choice(["Volvo AC Sleeper", "Semi-Sleeper AC", "AC Seater", "Non-AC Seater", "Luxury AC"])}',
            'source': source,
            'destination': dest,
            'departure_time': f'{dep_hour:02d}:{random.choice(["00", "30"])}',
            'arrival_time': f'{(dep_hour + duration_hrs) % 24:02d}:{random.choice(["00", "30"])}',
            'duration': f'{duration_hrs}h {random.choice([0, 30])}m',
            'travel_date': travel_date,
            'total_seats': random.choice([30, 36, 40, 44]),
            'available_seats': random.randint(2, 30),
            'base_price': random.randint(400, 2500),
            'operator': random.choice(BUS_OPERATORS),
            'bus_type': random.choice(['AC Sleeper', 'AC Semi-Sleeper', 'AC Seater', 'Non-AC Seater']),
            'boarding_points': [
                f'{source} Bus Stand',
                f'{source} Railway Station',
                f'{source} Central',
            ],
            'dropping_points': [
                f'{dest} Bus Stand',
                f'{dest} Railway Station',
                f'{dest} Central',
            ],
            'amenities': random.sample(['WiFi', 'Blanket', 'Water Bottle', 'Charging Point',
                                         'Reading Light', 'GPS Tracking'], random.randint(2, 5)),
            'seat_layout': '2+1',  # or '2+2'
        })


def seed_coupons():
    """Seed sample coupon codes."""
    print("  🎟 Seeding coupons...")
    coupons = [
        ('WELCOME10', 10, 500, 1000),
        ('TRAVEL20', 20, 2000, 500),
        ('FLIGHT15', 15, 3000, 200),
        ('HOTEL25', 25, 5000, 100),
        ('SUMMER30', 30, 4000, 150),
        ('FIRST50', 50, 1000, 50),
    ]
    for code, discount, min_amt, max_uses in coupons:
        try:
            Coupon.create(code, discount, min_amt, max_uses)
        except Exception:
            pass


def seed_blogs():
    """Seed sample blog posts."""
    print("  📝 Seeding blogs...")
    blogs = [
        {
            'title': 'Top 10 Hidden Gems in India You Must Visit',
            'content': '''India is a land of diverse landscapes and rich cultural heritage. While popular destinations like Goa, Jaipur, and Kerala attract millions of tourists, there are hidden gems waiting to be discovered. From the pristine beaches of Gokarna to the mystical valleys of Spiti, explore these lesser-known destinations that offer unique experiences away from the crowds. Each destination promises breathtaking views, authentic local cuisine, and memories that will last a lifetime.''',
            'author': 'TravelGo Team',
            'tags': ['india', 'hidden-gems', 'travel-tips']
        },
        {
            'title': 'Budget Travel Guide: How to Explore India Under ₹10,000',
            'content': '''Traveling doesn't have to burn a hole in your pocket. With careful planning and smart choices, you can explore incredible destinations across India without breaking the bank. This guide covers everything from finding the cheapest flights and trains to staying in budget-friendly accommodations. Learn the art of street food exploration, free attractions, and local transportation hacks that will make your trip both affordable and unforgettable.''',
            'author': 'TravelGo Team',
            'tags': ['budget', 'tips', 'backpacking']
        },
        {
            'title': '5 Best Hill Stations for a Summer Escape',
            'content': '''As temperatures soar across the plains, hill stations offer the perfect escape from the scorching heat. Shimla, Manali, Ooty, Darjeeling, and Munnar — each of these destinations brings something unique to the table. Whether you're seeking adventure, tranquility, or romance, these hill stations cater to every traveler's needs. Discover the best time to visit, must-see attractions, and insider tips for an unforgettable mountain getaway.''',
            'author': 'TravelGo Team',
            'tags': ['hill-stations', 'summer', 'nature']
        },
        {
            'title': 'The Ultimate Guide to Train Travel in India',
            'content': '''Indian Railways is one of the world's largest railway networks, connecting every corner of this vast nation. From luxury trains like the Palace on Wheels to the everyday Rajdhani Express, train travel in India is an experience in itself. Learn about different classes, booking tips, essential items to carry, and the most scenic railway routes that will make your journey as memorable as the destination.''',
            'author': 'TravelGo Team',
            'tags': ['trains', 'guide', 'railways']
        },
    ]
    for blog in blogs:
        try:
            Blog.create(**blog)
        except Exception:
            pass


if __name__ == '__main__':
    seed_all()
