from app import app
from models import db, Category

INITIAL_CATEGORIES = [
    {
        "name": "Men's Fashion",
        "slug": "mens-fashion",
        "description": "Contemporary fashion and clothing for men."
    },
    {
        "name": "Women's Fashion",
        "slug": "womens-fashion",
        "description": "Modern clothing and fashion for women."
    },
    {
        "name": "Footwear",
        "slug": "footwear",
        "description": "Sneakers, boots and casual footwear."
    },
    {
        "name": "Accessories",
        "slug": "accessories",
        "description": "Fashion accessories and complementary products."
    }
]


def seed_categories():
    with app.app_context():
        created = 0

        for item in INITIAL_CATEGORIES:
            existing = Category.query.filter_by(
                slug=item["slug"]
            ).first()

            if existing:
                print(f"Already exists: {item['name']}")
                continue

            db.session.add(Category(**item, is_active=True))
            created += 1

        db.session.commit()

        print(f"\nSuccessfully created {created} categories.")

        for category in Category.query.order_by(Category.name).all():
            print(f"{category.id}. {category.name} ({category.slug})")


if __name__ == "__main__":
    seed_categories()
