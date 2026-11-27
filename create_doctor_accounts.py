
from app import create_app, db
from app.models import User, Doctor
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():

    doctors = Doctor.query.order_by(Doctor.doctor_id).all()

    for doctor in doctors:

        user = None

        if doctor.user_id:
            user = db.session.get(User, doctor.user_id)

        if not user:
            email = (
                doctor.name.lower()
                .replace("dr. ", "")
                .replace(" ", ".")
                + "@xyzhospital.com"
            )

            user = User.query.filter_by(email=email).first()

        if not user:
            email = (
                doctor.name.lower()
                .replace("dr. ", "")
                .replace(" ", ".")
                + "@xyzhospital.com"
            )

            user = User(
                full_name=doctor.name,
                email=email,
                role="doctor",
                is_active=True
            )

            db.session.add(user)
            db.session.flush()

        password = "Doctor@" + str(doctor.doctor_id) + "123"

        user.password_hash = generate_password_hash(password)
        user.role = "doctor"
        user.is_active = True

        doctor.user_id = user.user_id

        print("Updated:", doctor.name)
        print("Email:", user.email)

    db.session.commit()

    print("All doctor login passwords updated successfully!")
