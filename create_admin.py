
from getpass import getpass
from app import create_app, db
from app.models import User
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():

    name = input("Enter admin name: ").strip()
    email = input("Enter admin email: ").strip().lower()
    password = getpass("Enter admin password: ")

    if not name or not email or len(password) < 8:
        print("Invalid details. Password must be at least 8 characters.")
    elif User.query.filter_by(email=email).first():
        print("This email already exists.")
    else:
        admin = User(
            full_name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="admin",
            is_active=True
        )

        db.session.add(admin)
        db.session.commit()

        print("Admin account created successfully!")
        print("Email:", email)
