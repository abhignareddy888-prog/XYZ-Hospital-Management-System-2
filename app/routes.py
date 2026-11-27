import csv
import io
from flask import make_response
from datetime import timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from datetime import date, datetime
import traceback

from flask import (
    Blueprint, render_template, request,
    redirect, url_for, flash
)
from flask_login import (
    login_user, logout_user, login_required, current_user
)
from werkzeug.security import (
    generate_password_hash, check_password_hash
)

from app import db
from app.models import (
    User, Patient, Doctor, Appointment,
    Prescription, Medicine, PrescriptionItem,
    Bill, BillItem
)

main = Blueprint("main", __name__)


# ==========================================
# HELPER - MONEY
# ==========================================

def money(value):
    return Decimal(str(value or 0)).quantize(
        Decimal("0.01"),
        rounding=ROUND_HALF_UP
    )


# ==========================================
# TEST BOOKING
# ==========================================

@main.route("/test-booking", methods=["GET", "POST"])
def test_booking():
    print("========== TEST ROUTE REACHED ==========", flush=True)
    print("METHOD:", request.method, flush=True)
    print("FORM DATA:", request.form, flush=True)
    return "Flask booking test is working!"


# ==========================================
# HOME
# ==========================================

@main.route("/")
def home():
    return redirect(url_for("main.login"))


# ==========================================
# REGISTER
# ==========================================

@main.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        age = request.form.get("age", type=int)
        gender = request.form.get("gender")
        contact_number = request.form.get("contact_number", "").strip()
        address = request.form.get("address", "").strip()

        if not all([
            full_name, email, password, age, gender,
            contact_number, address
        ]):
            flash("Please fill in all fields.", "danger")
            return redirect(url_for("main.register"))

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return redirect(url_for("main.register"))

        if age < 1 or age > 120:
            flash("Please enter a valid age.", "danger")
            return redirect(url_for("main.register"))

        if User.query.filter_by(email=email).first():
            flash("This email is already registered.", "danger")
            return redirect(url_for("main.register"))

        try:
            new_user = User(
                full_name=full_name,
                email=email,
                password_hash=generate_password_hash(password),
                role="patient",
                is_active=True
            )

            db.session.add(new_user)
            db.session.flush()

            new_patient = Patient(
                user_id=new_user.user_id,
                age=age,
                gender=gender,
                contact_number=contact_number,
                address=address
            )

            db.session.add(new_patient)
            db.session.commit()

            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("main.login"))

        except Exception as e:
            db.session.rollback()
            print("REGISTRATION ERROR:", repr(e), flush=True)
            traceback.print_exc()
            flash("Registration failed. Please try again.", "danger")

    return render_template("register.html")


# ==========================================
# LOGIN
# ==========================================

@main.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip().lower()

        user = User.query.filter_by(email=email).first()

        if (
            user
            and user.is_active
            and (user.role or "").lower() == role
            and check_password_hash(user.password_hash, password)
        ):

            login_user(user)
            flash("Welcome to XYZ Hospital!", "success")

            if role == "admin":
                return redirect(url_for("main.admin_dashboard"))
            elif role == "doctor":
                return redirect(url_for("main.doctor_dashboard"))
            elif role == "patient":
                return redirect(url_for("main.dashboard"))
            elif role == "pharmacy":
                return redirect(url_for("main.pharmacy_dashboard"))
            elif role == "billing":
                return redirect(url_for("main.billing_dashboard"))

        flash("Invalid email, password or login role.", "danger")

    return render_template("login.html")


# ==========================================
# DASHBOARD ROUTER
# ==========================================

@main.route("/dashboard")
@login_required
def dashboard():

    role = (current_user.role or "").lower()

    if role == "patient":
        return render_template_string_dashboard()
    elif role == "doctor":
        return redirect(url_for("main.doctor_dashboard"))
    elif role == "admin":
        return redirect(url_for("main.admin_dashboard"))
    elif role == "pharmacy":
        return redirect(url_for("main.pharmacy_dashboard"))
    elif role == "billing":
        return redirect(url_for("main.billing_dashboard"))

    return "Access denied!", 403


# ==========================================
# PATIENT DASHBOARD
# ==========================================

def render_template_string_dashboard():

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Patient Dashboard - XYZ Hospital</title>
        <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css"
              rel="stylesheet">
    </head>
    <body class="bg-light">
    <div class="container mt-5">
        <div class="card shadow p-4">
            <h1 class="text-primary">XYZ Hospital</h1>
            <h3>Welcome, {current_user.full_name}!</h3>
            <p>Your role: Patient</p>
            <hr>

            <a href="/doctors" class="btn btn-primary mb-3">
                Browse Doctors & Book Appointment
            </a>

            <a href="/my-appointments" class="btn btn-success mb-3">
                My Appointment History
            </a>

            <a href="/my-prescriptions" class="btn btn-info mb-3 text-white">
                My Prescriptions
            </a>

            <a href="/my-invoices" class="btn btn-warning mb-3">
                My Invoices
            </a>

            <a href="/logout" class="btn btn-danger">Logout</a>
        </div>
    </div>
    </body>
    </html>
    """


# ==========================================
# LOGOUT
# ==========================================

@main.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have logged out successfully.", "success")
    return redirect(url_for("main.login"))


# ==========================================
# DISPLAY DOCTORS
# ==========================================

@main.route("/doctors")
@login_required
def doctors():

    if (current_user.role or "").lower() != "patient":
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    all_doctors = Doctor.query.filter_by(is_available=True).all()

    return render_template("doctors.html", doctors=all_doctors)


# ==========================================
# BOOK APPOINTMENT
# ==========================================

@main.route("/book-appointment/<int:doctor_id>", methods=["GET", "POST"])
@login_required
def book_appointment(doctor_id):

    doctor = db.session.get(Doctor, doctor_id)

    if not doctor:
        return "Doctor not found!", 404

    if (current_user.role or "").lower() != "patient":
        flash("Only patients can book appointments.", "danger")
        return redirect(url_for("main.dashboard"))

    patient = Patient.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not patient:
        flash("Patient profile not found.", "danger")
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        try:
            appointment_date_text = request.form.get(
                "appointment_date", ""
            ).strip()
            time_slot = request.form.get("time_slot", "").strip()

            allowed_slots = {
                "09:00 AM - 09:30 AM": "09:00",
                "09:30 AM - 10:00 AM": "09:30",
                "10:00 AM - 10:30 AM": "10:00",
                "10:30 AM - 11:00 AM": "10:30",
                "11:00 AM - 11:30 AM": "11:00",
                "02:00 PM - 02:30 PM": "14:00",
                "02:30 PM - 03:00 PM": "14:30"
            }

            if not appointment_date_text or not time_slot:
                flash("Please select date and time.", "danger")
                return render_template(
                    "book_appointment.html",
                    doctor=doctor,
                    today=date.today().isoformat()
                )

            selected_date = date.fromisoformat(appointment_date_text)

            if selected_date < date.today():
                flash("Please select a future date.", "danger")
                return render_template(
                    "book_appointment.html",
                    doctor=doctor,
                    today=date.today().isoformat()
                )

            time_value = allowed_slots.get(time_slot, time_slot)

            valid_slots = set(allowed_slots.values())

            if time_value not in valid_slots:
                flash("Invalid time slot selected.", "danger")
                return render_template(
                    "book_appointment.html",
                    doctor=doctor,
                    today=date.today().isoformat()
                )

            selected_time = datetime.strptime(
                time_value, "%H:%M"
            ).time()

            existing = Appointment.query.filter_by(
                doctor_id=doctor_id,
                appointment_date=selected_date,
                time_slot=selected_time
            ).first()

            if existing:
                flash("This time slot is already booked.", "danger")
                return render_template(
                    "book_appointment.html",
                    doctor=doctor,
                    today=date.today().isoformat()
                )

            appointment = Appointment(
                patient_id=patient.patient_id,
                doctor_id=doctor_id,
                appointment_date=selected_date,
                time_slot=selected_time,
                status="Pending"
            )

            db.session.add(appointment)
            db.session.commit()

            flash("Appointment booked successfully!", "success")
            return redirect(url_for("main.dashboard"))

        except Exception as e:
            db.session.rollback()
            print("BOOKING ERROR:", repr(e), flush=True)
            traceback.print_exc()
            flash("Booking failed. Please try again.", "danger")

    return render_template(
        "book_appointment.html",
        doctor=doctor,
        today=date.today().isoformat()
    )


# ==========================================
# PATIENT APPOINTMENT HISTORY
# ==========================================

@main.route("/my-appointments")
@login_required
def my_appointments():

    if (current_user.role or "").lower() != "patient":
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    patient = Patient.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not patient:
        flash("Patient profile not found.", "danger")
        return redirect(url_for("main.dashboard"))

    appointments = (
        db.session.query(Appointment, Doctor)
        .join(Doctor, Appointment.doctor_id == Doctor.doctor_id)
        .filter(Appointment.patient_id == patient.patient_id)
        .order_by(
            Appointment.appointment_date.desc(),
            Appointment.time_slot.desc()
        )
        .all()
    )

    return render_template(
        "my_appointments.html",
        appointments=appointments
    )


# ==========================================
# PATIENT PRESCRIPTION HISTORY
# ==========================================

@main.route("/my-prescriptions")
@login_required
def my_prescriptions():

    if (current_user.role or "").lower() != "patient":
        flash("Only patients can access prescriptions.", "danger")
        return redirect(url_for("main.dashboard"))

    patient = Patient.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not patient:
        flash("Patient profile not found.", "danger")
        return redirect(url_for("main.dashboard"))

    prescriptions = (
        db.session.query(Prescription, Appointment, Doctor)
        .join(
            Appointment,
            Prescription.appointment_id == Appointment.appointment_id
        )
        .join(
            Doctor,
            Appointment.doctor_id == Doctor.doctor_id
        )
        .filter(
            Appointment.patient_id == patient.patient_id
        )
        .order_by(Prescription.prescription_date.desc())
        .all()
    )

    prescription_records = []

    for prescription, appointment, doctor in prescriptions:

        items = (
            db.session.query(PrescriptionItem, Medicine)
            .join(
                Medicine,
                PrescriptionItem.medicine_id == Medicine.medicine_id
            )
            .filter(
                PrescriptionItem.prescription_id ==
                prescription.prescription_id
            )
            .all()
        )

        prescription_records.append({
            "prescription": prescription,
            "appointment": appointment,
            "doctor": doctor,
            "items": items
        })

    return render_template(
        "my_prescriptions.html",
        prescription_records=prescription_records
    )


# ==========================================
# PATIENT INVOICE HISTORY
# ==========================================

@main.route("/my-invoices")
@login_required
def my_invoices():

    if (current_user.role or "").lower() != "patient":
        flash("Only patients can access invoices.", "danger")
        return redirect(url_for("main.dashboard"))

    patient = Patient.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not patient:
        flash("Patient profile not found.", "danger")
        return redirect(url_for("main.dashboard"))

    invoices = (
        db.session.query(Bill, Appointment, Doctor)
        .join(
            Appointment,
            Bill.appointment_id == Appointment.appointment_id
        )
        .join(
            Doctor,
            Appointment.doctor_id == Doctor.doctor_id
        )
        .filter(
            Appointment.patient_id == patient.patient_id
        )
        .order_by(Bill.bill_id.desc())
        .all()
    )

    return render_template(
        "my_invoices.html",
        invoices=invoices
    )


# ==========================================
# CANCEL APPOINTMENT
# ==========================================

@main.route("/cancel-appointment/<int:appointment_id>", methods=["POST"])
@login_required
def cancel_appointment(appointment_id):

    if (current_user.role or "").lower() != "patient":
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    patient = Patient.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not patient:
        flash("Patient profile not found.", "danger")
        return redirect(url_for("main.dashboard"))

    appointment = Appointment.query.filter_by(
        appointment_id=appointment_id,
        patient_id=patient.patient_id
    ).first()

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("main.my_appointments"))

    if appointment.status != "Pending":
        flash("Only pending appointments can be cancelled.", "warning")
        return redirect(url_for("main.my_appointments"))

    try:
        appointment.status = "Cancelled"
        db.session.commit()
        flash("Appointment cancelled successfully.", "success")

    except Exception as e:
        db.session.rollback()
        print("CANCELLATION ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to cancel appointment.", "danger")

    return redirect(url_for("main.my_appointments"))


# ==========================================
# DOCTOR DASHBOARD
# ==========================================

@main.route("/doctor-dashboard")
@login_required
def doctor_dashboard():

    if (current_user.role or "").lower() != "doctor":
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    doctor = Doctor.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not doctor:
        flash("Doctor profile not found.", "danger")
        return redirect(url_for("main.login"))

    appointments = (
        db.session.query(Appointment, Patient, User)
        .join(Patient, Appointment.patient_id == Patient.patient_id)
        .join(User, Patient.user_id == User.user_id)
        .filter(Appointment.doctor_id == doctor.doctor_id)
        .order_by(Appointment.appointment_date, Appointment.time_slot)
        .all()
    )

    return render_template(
        "doctor_dashboard.html",
        doctor=doctor,
        appointments=appointments
    )


# ==========================================
# DOCTOR UPDATE APPOINTMENT STATUS
# ==========================================

@main.route("/update-appointment-status/<int:appointment_id>", methods=["POST"])
@login_required
def update_appointment_status(appointment_id):

    if (current_user.role or "").lower() != "doctor":
        flash("Only doctors can update appointment status.", "danger")
        return redirect(url_for("main.dashboard"))

    doctor = Doctor.query.filter_by(
        user_id=current_user.user_id
    ).first()

    if not doctor:
        flash("Doctor profile not found.", "danger")
        return redirect(url_for("main.login"))

    new_status = request.form.get("status", "").strip().title()

    if new_status not in ["Approved", "Rejected"]:
        flash("Invalid appointment status.", "danger")
        return redirect(url_for("main.doctor_dashboard"))

    appointment = Appointment.query.filter_by(
        appointment_id=appointment_id,
        doctor_id=doctor.doctor_id
    ).first()

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("main.doctor_dashboard"))

    if appointment.status != "Pending":
        flash("Only pending appointments can be updated.", "warning")
        return redirect(url_for("main.doctor_dashboard"))

    try:
        appointment.status = new_status
        db.session.commit()
        flash(f"Appointment {new_status.lower()} successfully.", "success")

    except Exception as e:
        db.session.rollback()
        print("APPOINTMENT STATUS ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to update appointment.", "danger")

    return redirect(url_for("main.doctor_dashboard"))


# ==========================================
# ADMIN DASHBOARD
# ==========================================

@main.route("/admin-dashboard")
@login_required
def admin_dashboard():

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can access this page.", "danger")
        return redirect(url_for("main.dashboard"))

    total_patients = Patient.query.count()
    total_doctors = Doctor.query.count()
    total_appointments = Appointment.query.count()

    pending_appointments = Appointment.query.filter_by(status="Pending").count()
    approved_appointments = Appointment.query.filter_by(status="Approved").count()
    completed_appointments = Appointment.query.filter_by(status="Completed").count()
    rejected_appointments = Appointment.query.filter_by(status="Rejected").count()
    cancelled_appointments = Appointment.query.filter_by(status="Cancelled").count()

    patients = (
        db.session.query(Patient, User)
        .join(User, Patient.user_id == User.user_id)
        .order_by(User.full_name)
        .all()
    )

    doctors = Doctor.query.order_by(Doctor.doctor_id).all()

    appointments = (
        db.session.query(Appointment, Patient, Doctor, User)
        .join(Patient, Appointment.patient_id == Patient.patient_id)
        .join(Doctor, Appointment.doctor_id == Doctor.doctor_id)
        .join(User, Patient.user_id == User.user_id)
        .order_by(
            Appointment.appointment_date.desc(),
            Appointment.time_slot.desc()
        )
        .all()
    )

    pharmacy_staff = User.query.filter_by(
        role="pharmacy"
    ).order_by(User.full_name).all()

    billing_staff = User.query.filter_by(
        role="billing"
    ).order_by(User.full_name).all()

    return render_template(
        "admin_dashboard.html",
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=total_appointments,
        pending_appointments=pending_appointments,
        approved_appointments=approved_appointments,
        completed_appointments=completed_appointments,
        rejected_appointments=rejected_appointments,
        cancelled_appointments=cancelled_appointments,
        patients=patients,
        doctors=doctors,
        appointments=appointments,
        pharmacy_staff=pharmacy_staff,
        billing_staff=billing_staff
    )


# ==========================================
# ADMIN UPDATE APPOINTMENT
# ==========================================

@main.route("/admin-update-appointment/<int:appointment_id>", methods=["POST"])
@login_required
def admin_update_appointment(appointment_id):

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can update appointments.", "danger")
        return redirect(url_for("main.dashboard"))

    new_status = request.form.get("status", "").strip()

    allowed_statuses = [
        "Pending", "Approved", "Rejected", "Completed", "Cancelled"
    ]

    if new_status not in allowed_statuses:
        flash("Invalid appointment status.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    appointment = db.session.get(Appointment, appointment_id)

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    try:
        appointment.status = new_status
        db.session.commit()
        flash(
            f"Appointment #{appointment_id} updated to {new_status}.",
            "success"
        )

    except Exception as e:
        db.session.rollback()
        print("ADMIN UPDATE ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to update appointment.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# ADMIN ADD DOCTOR
# ==========================================

@main.route("/admin-add-doctor", methods=["POST"])
@login_required
def admin_add_doctor():

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can add doctors.", "danger")
        return redirect(url_for("main.dashboard"))

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    specialization = request.form.get("specialization", "").strip()
    contact_number = request.form.get("contact_number", "").strip()

    try:
        consultation_fee = Decimal(request.form.get("consultation_fee", ""))
    except (ValueError, TypeError, InvalidOperation):
        consultation_fee = Decimal("-1")

    if not all([name, email, password, specialization, contact_number]):
        flash("Please fill in all doctor details.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if len(password) < 8:
        flash("Password must contain at least 8 characters.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if not consultation_fee.is_finite() or consultation_fee < 0:
        flash("Please enter a valid consultation fee.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if User.query.filter_by(email=email).first():
        flash("This email is already registered.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    try:
        new_user = User(
            full_name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="doctor",
            is_active=True
        )

        db.session.add(new_user)
        db.session.flush()

        new_doctor = Doctor(
            user_id=new_user.user_id,
            name=name,
            specialization=specialization,
            contact_number=contact_number,
            consultation_fee=consultation_fee,
            is_available=True
        )

        db.session.add(new_doctor)
        db.session.commit()
        flash("New doctor added successfully!", "success")

    except Exception as e:
        db.session.rollback()
        print("ADD DOCTOR ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to add doctor.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# ADMIN DELETE DOCTOR
# ==========================================

@main.route("/admin-delete-doctor/<int:doctor_id>", methods=["POST"])
@login_required
def admin_delete_doctor(doctor_id):

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can delete doctors.", "danger")
        return redirect(url_for("main.dashboard"))

    doctor = db.session.get(Doctor, doctor_id)

    if not doctor:
        flash("Doctor not found.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if Appointment.query.filter_by(doctor_id=doctor_id).count() > 0:
        flash(
            "This doctor has appointment records and cannot be deleted.",
            "warning"
        )
        return redirect(url_for("main.admin_dashboard"))

    try:
        linked_user = db.session.get(User, doctor.user_id) if doctor.user_id else None
        db.session.delete(doctor)

        if linked_user:
            db.session.delete(linked_user)

        db.session.commit()
        flash("Doctor deleted successfully.", "success")

    except Exception as e:
        db.session.rollback()
        print("DELETE DOCTOR ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to delete doctor.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# ADMIN EDIT DOCTOR
# ==========================================

@main.route("/admin-edit-doctor/<int:doctor_id>", methods=["POST"])
@login_required
def admin_edit_doctor(doctor_id):

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can edit doctors.", "danger")
        return redirect(url_for("main.dashboard"))

    doctor = db.session.get(Doctor, doctor_id)

    if not doctor:
        flash("Doctor not found.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    name = request.form.get("name", "").strip()
    specialization = request.form.get("specialization", "").strip()
    contact_number = request.form.get("contact_number", "").strip()
    availability = request.form.get("is_available", "").strip()

    try:
        consultation_fee = Decimal(request.form.get("consultation_fee", ""))
    except (ValueError, TypeError, InvalidOperation):
        consultation_fee = Decimal("-1")

    if not all([name, specialization, contact_number]):
        flash("Please fill in all doctor details.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if not consultation_fee.is_finite() or consultation_fee < 0:
        flash("Please enter a valid consultation fee.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if availability not in ["true", "false"]:
        flash("Please select doctor availability.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    try:
        doctor.name = name
        doctor.specialization = specialization
        doctor.contact_number = contact_number
        doctor.consultation_fee = consultation_fee
        doctor.is_available = availability == "true"

        if doctor.user_id:
            linked_user = db.session.get(User, doctor.user_id)
            if linked_user:
                linked_user.full_name = name

        db.session.commit()
        flash("Doctor details updated successfully!", "success")

    except Exception as e:
        db.session.rollback()
        print("EDIT DOCTOR ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to update doctor details.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# ADMIN ADD PHARMACY STAFF
# ==========================================

@main.route("/admin-add-pharmacy-staff", methods=["POST"])
@login_required
def admin_add_pharmacy_staff():

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can add pharmacy staff.", "danger")
        return redirect(url_for("main.dashboard"))

    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not full_name or not email or not password:
        flash("Please fill in all pharmacy staff details.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if len(password) < 8:
        flash("Password must contain at least 8 characters.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if User.query.filter_by(email=email).first():
        flash("This email is already registered.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    try:
        staff = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role="pharmacy",
            is_active=True
        )

        db.session.add(staff)
        db.session.commit()
        flash("Pharmacy staff account created successfully!", "success")

    except Exception as e:
        db.session.rollback()
        print("ADD PHARMACY STAFF ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to create pharmacy staff account.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# ADMIN ADD BILLING STAFF
# ==========================================

@main.route("/admin-add-billing-staff", methods=["POST"])
@login_required
def admin_add_billing_staff():

    if (current_user.role or "").lower() != "admin":
        flash("Only administrators can add billing staff.", "danger")
        return redirect(url_for("main.dashboard"))

    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not full_name or not email or not password:
        flash("Please fill in all billing staff details.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if len(password) < 8:
        flash("Password must contain at least 8 characters.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    if User.query.filter_by(email=email).first():
        flash("This email is already registered.", "danger")
        return redirect(url_for("main.admin_dashboard"))

    try:
        staff = User(
            full_name=full_name,
            email=email,
            password_hash=generate_password_hash(password),
            role="billing",
            is_active=True
        )

        db.session.add(staff)
        db.session.commit()
        flash("Billing staff account created successfully!", "success")

    except Exception as e:
        db.session.rollback()
        print("ADD BILLING STAFF ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to create billing staff account.", "danger")

    return redirect(url_for("main.admin_dashboard"))


# ==========================================
# DOCTOR WRITE PRESCRIPTION
# ==========================================

@main.route("/write-prescription/<int:appointment_id>", methods=["GET", "POST"])
@login_required
def write_prescription(appointment_id):

    if (current_user.role or "").lower() != "doctor":
        flash("Only doctors can write prescriptions.", "danger")
        return redirect(url_for("main.dashboard"))

    doctor = Doctor.query.filter_by(user_id=current_user.user_id).first()

    if not doctor:
        flash("Doctor profile not found.", "danger")
        return redirect(url_for("main.login"))

    appointment = Appointment.query.filter_by(
        appointment_id=appointment_id,
        doctor_id=doctor.doctor_id
    ).first()

    if not appointment:
        flash("Appointment not found.", "danger")
        return redirect(url_for("main.doctor_dashboard"))

    if appointment.status not in ["Approved", "Completed"]:
        flash("Prescriptions can only be written for approved or completed appointments.", "warning")
        return redirect(url_for("main.doctor_dashboard"))

    if Prescription.query.filter_by(appointment_id=appointment_id).first():
        flash("A prescription already exists for this appointment.", "warning")
        return redirect(url_for("main.doctor_dashboard"))

    medicines = Medicine.query.filter(
        Medicine.is_active.is_(True),
        Medicine.stock_quantity > 0
    ).order_by(Medicine.medicine_name).all()

    if request.method == "POST":

        diagnosis = request.form.get("diagnosis", "").strip()
        medicine_ids = request.form.getlist("medicine_id")
        dosages = request.form.getlist("dosage")
        durations = request.form.getlist("duration")
        quantities = request.form.getlist("quantity")

        if not diagnosis:
            flash("Please enter the diagnosis.", "danger")
        elif not medicine_ids:
            flash("Please select at least one medicine.", "danger")
        elif not (
            len(medicine_ids) == len(dosages)
            == len(durations) == len(quantities)
        ):
            flash("Invalid medicine details submitted.", "danger")
        else:
            try:
                prescription = Prescription(
                    appointment_id=appointment_id,
                    prescription_date=date.today(),
                    diagnosis=diagnosis
                )

                db.session.add(prescription)
                db.session.flush()

                selected_ids = []

                for i in range(len(medicine_ids)):
                    medicine_id = int(medicine_ids[i])
                    quantity = int(quantities[i])
                    dosage = dosages[i].strip()
                    duration = durations[i].strip()

                    if medicine_id in selected_ids:
                        raise ValueError("Do not select the same medicine more than once.")

                    selected_ids.append(medicine_id)

                    medicine = db.session.get(Medicine, medicine_id)

                    if not medicine or not medicine.is_active or medicine.stock_quantity <= 0:
                        raise ValueError("Selected medicine is unavailable.")

                    if quantity <= 0:
                        raise ValueError("Medicine quantity must be greater than zero.")

                    if quantity > medicine.stock_quantity:
                        raise ValueError(
                            f"Insufficient stock for {medicine.medicine_name}. "
                            f"Available: {medicine.stock_quantity}."
                        )

                    if not dosage or not duration:
                        raise ValueError("Please enter dosage and duration for every medicine.")

                    db.session.add(PrescriptionItem(
                        prescription_id=prescription.prescription_id,
                        medicine_id=medicine_id,
                        dosage=dosage,
                        duration=duration,
                        quantity=quantity,
                        dispense_status="Pending"
                    ))

                db.session.commit()
                flash("Prescription saved successfully!", "success")
                return redirect(url_for("main.doctor_dashboard"))

            except (ValueError, TypeError) as e:
                db.session.rollback()
                flash(str(e), "danger")

            except Exception as e:
                db.session.rollback()
                print("PRESCRIPTION ERROR:", repr(e), flush=True)
                traceback.print_exc()
                flash("Unable to save prescription. Please try again.", "danger")

    return render_template(
        "write_prescription.html",
        doctor=doctor,
        appointment=appointment,
        medicines=medicines
    )


# ==========================================
# PHARMACY DASHBOARD
# ==========================================

@main.route("/pharmacy-dashboard")
@login_required
def pharmacy_dashboard():

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can access this page.", "danger")
        return redirect(url_for("main.dashboard"))

    base_query = db.session.query(
        PrescriptionItem, Prescription, Appointment,
        Patient, User, Doctor
    ).join(
        Prescription,
        PrescriptionItem.prescription_id == Prescription.prescription_id
    ).join(
        Appointment,
        Prescription.appointment_id == Appointment.appointment_id
    ).join(
        Patient,
        Appointment.patient_id == Patient.patient_id
    ).join(
        User,
        Patient.user_id == User.user_id
    ).join(
        Doctor,
        Appointment.doctor_id == Doctor.doctor_id
    )

    pending_items = base_query.filter(
        PrescriptionItem.dispense_status == "Pending"
    ).order_by(Prescription.prescription_date.desc()).all()

    dispensed_items = base_query.filter(
        PrescriptionItem.dispense_status == "Dispensed"
    ).order_by(Prescription.prescription_date.desc()).all()

    return render_template(
        "pharmacy_dashboard.html",
        pending_items=pending_items,
        dispensed_items=dispensed_items
    )


# ==========================================
# GENERATE APPOINTMENT BILL
# ==========================================

def generate_appointment_bill(prescription):

    appointment = (
        Appointment.query
        .filter_by(appointment_id=prescription.appointment_id)
        .with_for_update()
        .first()
    )

    if not appointment:
        raise ValueError("Appointment not found for billing.")

    existing_bill = Bill.query.filter_by(
        appointment_id=appointment.appointment_id
    ).first()

    if existing_bill:
        return existing_bill, False

    prescription_items = PrescriptionItem.query.filter_by(
        prescription_id=prescription.prescription_id
    ).all()

    if not prescription_items:
        raise ValueError("No prescription items found.")

    if any(item.dispense_status != "Dispensed" for item in prescription_items):
        return None, False

    doctor = db.session.get(Doctor, appointment.doctor_id)

    if not doctor:
        raise ValueError("Doctor details not found.")

    appointment_fee = money(doctor.consultation_fee)

    if appointment_fee < 0:
        raise ValueError("Invalid doctor consultation fee.")

    medical_fee = Decimal("0.00")
    medicine_charges = []

    for item in prescription_items:

        medicine = db.session.get(Medicine, item.medicine_id)

        if not medicine:
            raise ValueError(
                f"Medicine not found for prescription item {item.item_id}."
            )

        unit_price = money(medicine.unit_price)
        quantity = int(item.quantity)

        if quantity <= 0 or unit_price < 0:
            raise ValueError("Invalid medicine quantity or price.")

        subtotal = money(unit_price * quantity)
        medical_fee += subtotal

        medicine_charges.append({
            "description": (
                f"{medicine.medicine_name} - "
                f"{item.dosage} - {item.duration}"
            ),
            "quantity": quantity,
            "unit_price": unit_price,
            "subtotal": subtotal
        })

    total_amount = money(appointment_fee + medical_fee)

    bill = Bill(
        appointment_id=appointment.appointment_id,
        total_amount=total_amount,
        payment_status="Pending"
    )

    db.session.add(bill)
    db.session.flush()

    db.session.add(BillItem(
        bill_id=bill.bill_id,
        description=f"Appointment Fee - Dr. {doctor.name}",
        quantity=1,
        unit_price=appointment_fee,
        subtotal=appointment_fee
    ))

    for charge in medicine_charges:
        db.session.add(BillItem(
            bill_id=bill.bill_id,
            description=charge["description"],
            quantity=charge["quantity"],
            unit_price=charge["unit_price"],
            subtotal=charge["subtotal"]
        ))

    return bill, True


# ==========================================
# PHARMACY DISPENSE MEDICINE
# ==========================================

@main.route("/dispense-medicine/<int:item_id>", methods=["POST"])
@login_required
def dispense_medicine(item_id):

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can dispense medicines.", "danger")
        return redirect(url_for("main.dashboard"))

    try:
        item = (
            PrescriptionItem.query
            .filter_by(item_id=item_id)
            .with_for_update()
            .first()
        )

        if not item:
            raise ValueError("Prescription item not found.")

        if item.dispense_status != "Pending":
            raise ValueError("This medicine has already been dispensed.")

        medicine = (
            Medicine.query
            .filter_by(medicine_id=item.medicine_id)
            .with_for_update()
            .first()
        )

        if not medicine:
            raise ValueError("Medicine not found in inventory.")

        if not medicine.is_active:
            raise ValueError("This medicine is inactive.")

        if medicine.expiry_date and medicine.expiry_date < date.today():
            raise ValueError("This medicine has expired and cannot be dispensed.")

        if medicine.stock_quantity < item.quantity:
            raise ValueError(
                f"Insufficient stock for {medicine.medicine_name}. "
                f"Available: {medicine.stock_quantity}, "
                f"Required: {item.quantity}."
            )

        medicine.stock_quantity -= item.quantity
        item.dispense_status = "Dispensed"

        prescription = db.session.get(Prescription, item.prescription_id)

        if not prescription:
            raise ValueError("Prescription not found.")

        bill, bill_created = generate_appointment_bill(prescription)

        db.session.commit()

        success_message = (
            f"{medicine.medicine_name} dispensed successfully! "
            f"Remaining stock: {medicine.stock_quantity}."
        )

        if bill_created and bill:
            success_message += (
                f" Bill #{bill.bill_id} generated successfully. "
                f"Total amount: ₹{bill.total_amount}."
            )
        elif bill:
            success_message += f" Bill #{bill.bill_id} already exists."
        else:
            success_message += (
                " Waiting for the remaining prescribed medicines "
                "to be dispensed before generating the bill."
            )

        flash(success_message, "success")

    except ValueError as e:
        db.session.rollback()
        flash(str(e), "danger")

    except Exception as e:
        db.session.rollback()
        print("DISPENSE / BILL ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to dispense medicine or generate bill.", "danger")

    return redirect(url_for("main.pharmacy_dashboard"))


# ==========================================
# MEDICINE INVENTORY
# ==========================================

@main.route("/medicine-inventory")
@login_required
def medicine_inventory():

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can access inventory.", "danger")
        return redirect(url_for("main.dashboard"))

    medicines = Medicine.query.order_by(Medicine.medicine_name).all()

    low_stock_medicines = Medicine.query.filter(
        Medicine.is_active.is_(True),
        Medicine.stock_quantity <= 10
    ).order_by(Medicine.stock_quantity).all()

    return render_template(
        "medicine_inventory.html",
        medicines=medicines,
        low_stock_medicines=low_stock_medicines
    )


# ==========================================
# ADD MEDICINE
# ==========================================

@main.route("/add-medicine", methods=["POST"])
@login_required
def add_medicine():

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can add medicines.", "danger")
        return redirect(url_for("main.dashboard"))

    medicine_name = request.form.get("medicine_name", "").strip()
    dosage = request.form.get("dosage", "").strip()

    try:
        stock_quantity = int(request.form.get("stock_quantity", ""))
        unit_price = Decimal(request.form.get("unit_price", ""))
    except (ValueError, TypeError, InvalidOperation):
        flash("Enter valid stock quantity and price.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    expiry_text = request.form.get("expiry_date", "").strip()

    if not medicine_name:
        flash("Medicine name is required.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    if stock_quantity < 0 or not unit_price.is_finite() or unit_price < 0:
        flash("Enter valid non-negative stock and price.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    try:
        expiry_date = date.fromisoformat(expiry_text) if expiry_text else None

        if expiry_date and expiry_date < date.today():
            flash("Expiry date cannot be in the past.", "danger")
            return redirect(url_for("main.medicine_inventory"))

        medicine = Medicine(
            medicine_name=medicine_name,
            dosage=dosage or None,
            stock_quantity=stock_quantity,
            unit_price=unit_price,
            expiry_date=expiry_date,
            is_active=True
        )

        db.session.add(medicine)
        db.session.commit()
        flash("Medicine added successfully!", "success")

    except ValueError:
        db.session.rollback()
        flash("Invalid expiry date.", "danger")

    except Exception as e:
        db.session.rollback()
        print("ADD MEDICINE ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to add medicine.", "danger")

    return redirect(url_for("main.medicine_inventory"))


# ==========================================
# EDIT MEDICINE
# ==========================================

@main.route("/edit-medicine/<int:medicine_id>", methods=["POST"])
@login_required
def edit_medicine(medicine_id):

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can edit medicines.", "danger")
        return redirect(url_for("main.dashboard"))

    medicine = db.session.get(Medicine, medicine_id)

    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    medicine_name = request.form.get("medicine_name", "").strip()
    dosage = request.form.get("dosage", "").strip()
    expiry_text = request.form.get("expiry_date", "").strip()

    try:
        unit_price = Decimal(request.form.get("unit_price", ""))
    except (ValueError, TypeError, InvalidOperation):
        flash("Enter a valid price.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    if not medicine_name:
        flash("Medicine name is required.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    if not unit_price.is_finite() or unit_price < 0:
        flash("Enter a valid non-negative price.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    try:
        expiry_date = date.fromisoformat(expiry_text) if expiry_text else None

        if expiry_date and expiry_date < date.today():
            flash("Expiry date cannot be in the past.", "danger")
            return redirect(url_for("main.medicine_inventory"))

        medicine.medicine_name = medicine_name
        medicine.dosage = dosage or None
        medicine.unit_price = unit_price
        medicine.expiry_date = expiry_date

        db.session.commit()
        flash("Medicine details updated successfully!", "success")

    except ValueError:
        db.session.rollback()
        flash("Invalid expiry date.", "danger")

    except Exception as e:
        db.session.rollback()
        print("EDIT MEDICINE ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to update medicine.", "danger")

    return redirect(url_for("main.medicine_inventory"))


# ==========================================
# ADD MEDICINE STOCK
# ==========================================

@main.route("/add-medicine-stock/<int:medicine_id>", methods=["POST"])
@login_required
def add_medicine_stock(medicine_id):

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can update stock.", "danger")
        return redirect(url_for("main.dashboard"))

    try:
        quantity = int(request.form.get("quantity", ""))
    except (ValueError, TypeError):
        flash("Enter a valid stock quantity.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    if quantity <= 0:
        flash("Stock quantity must be greater than zero.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    try:
        medicine = (
            Medicine.query
            .filter_by(medicine_id=medicine_id)
            .with_for_update()
            .first()
        )

        if not medicine:
            flash("Medicine not found.", "danger")
            return redirect(url_for("main.medicine_inventory"))

        medicine.stock_quantity += quantity
        db.session.commit()

        flash(
            f"{medicine.medicine_name}: {quantity} units added. "
            f"New stock: {medicine.stock_quantity}.",
            "success"
        )

    except Exception as e:
        db.session.rollback()
        print("STOCK UPDATE ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to update stock.", "danger")

    return redirect(url_for("main.medicine_inventory"))


# ==========================================
# DEACTIVATE MEDICINE
# ==========================================

@main.route("/deactivate-medicine/<int:medicine_id>", methods=["POST"])
@login_required
def deactivate_medicine(medicine_id):

    if (current_user.role or "").lower() != "pharmacy":
        flash("Only pharmacy staff can deactivate medicines.", "danger")
        return redirect(url_for("main.dashboard"))

    medicine = db.session.get(Medicine, medicine_id)

    if not medicine:
        flash("Medicine not found.", "danger")
        return redirect(url_for("main.medicine_inventory"))

    try:
        medicine.is_active = False
        db.session.commit()
        flash(f"{medicine.medicine_name} deactivated successfully.", "success")

    except Exception as e:
        db.session.rollback()
        print("DEACTIVATE MEDICINE ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to deactivate medicine.", "danger")

    return redirect(url_for("main.medicine_inventory"))


# ==========================================
# BILLING DASHBOARD
# ==========================================

@main.route("/billing-dashboard")
@login_required
def billing_dashboard():

    if (current_user.role or "").lower() != "billing":
        flash("Only billing staff can access this page.", "danger")
        return redirect(url_for("main.dashboard"))

    bills = (
        db.session.query(Bill, Appointment, Patient, User, Doctor)
        .join(Appointment, Bill.appointment_id == Appointment.appointment_id)
        .join(Patient, Appointment.patient_id == Patient.patient_id)
        .join(User, Patient.user_id == User.user_id)
        .join(Doctor, Appointment.doctor_id == Doctor.doctor_id)
        .order_by(Bill.bill_id.desc())
        .all()
    )

    total_bills = Bill.query.count()
    pending_bills = Bill.query.filter_by(payment_status="Pending").count()
    paid_bills = Bill.query.filter_by(payment_status="Paid").count()

    total_collection = sum(
        (money(b.total_amount) for b in Bill.query.filter_by(
            payment_status="Paid"
        ).all()),
        Decimal("0.00")
    )

    pending_collection = sum(
        (money(b.total_amount) for b in Bill.query.filter_by(
            payment_status="Pending"
        ).all()),
        Decimal("0.00")
    )

    return render_template(
        "billing_dashboard.html",
        bills=bills,
        total_bills=total_bills,
        pending_bills=pending_bills,
        paid_bills=paid_bills,
        total_collection=total_collection,
        pending_collection=pending_collection
    )


# ==========================================
# BILLING - RECORD PAYMENT
# ==========================================

@main.route("/record-payment/<int:bill_id>", methods=["POST"])
@login_required
def record_payment(bill_id):

    if (current_user.role or "").lower() != "billing":
        flash("Only billing staff can record payments.", "danger")
        return redirect(url_for("main.dashboard"))

    bill = db.session.get(Bill, bill_id)

    if not bill:
        flash("Bill not found.", "danger")
        return redirect(url_for("main.billing_dashboard"))

    payment_method = request.form.get("payment_method", "").strip()

    if payment_method not in ["Cash", "UPI", "Card"]:
        flash("Please select a valid payment method.", "danger")
        return redirect(url_for("main.billing_dashboard"))

    if bill.payment_status == "Paid":
        flash("This bill has already been paid.", "warning")
        return redirect(url_for("main.billing_dashboard"))

    if bill.payment_status == "Refunded":
        flash("Refunded bills cannot be marked as paid here.", "warning")
        return redirect(url_for("main.billing_dashboard"))

    try:
        bill.payment_method = payment_method
        bill.payment_status = "Paid"
        bill.payment_date = datetime.now()

        db.session.commit()

        flash(
            f"Payment recorded successfully for Bill #{bill.bill_id}.",
            "success"
        )

    except Exception as e:
        db.session.rollback()
        print("PAYMENT ERROR:", repr(e), flush=True)
        traceback.print_exc()
        flash("Unable to record payment.", "danger")

    return redirect(url_for("main.billing_dashboard"))


# ==========================================
# VIEW BILL DETAILS
# ==========================================

@main.route("/view-bill/<int:bill_id>")
@login_required
def view_bill(bill_id):

    role = (current_user.role or "").lower()

    if role not in ["billing", "admin", "patient"]:
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    bill = db.session.get(Bill, bill_id)

    if not bill:
        flash("Bill not found.", "danger")
        return redirect(url_for("main.dashboard"))

    appointment = db.session.get(
        Appointment,
        bill.appointment_id
    )

    if not appointment:
        flash("Appointment details not found.", "danger")
        return redirect(url_for("main.dashboard"))

    # Patient access is restricted to their own invoice.
    if role == "patient":

        patient_check = Patient.query.filter_by(
            user_id=current_user.user_id
        ).first()

        if (
            not patient_check
            or appointment.patient_id != patient_check.patient_id
        ):
            flash(
                "You are not authorized to view this invoice.",
                "danger"
            )
            return redirect(url_for("main.dashboard"))

    patient = db.session.get(
        Patient,
        appointment.patient_id
    )

    doctor = db.session.get(
        Doctor,
        appointment.doctor_id
    )

    patient_user = (
        db.session.get(User, patient.user_id)
        if patient else None
    )

    bill_items = BillItem.query.filter_by(
        bill_id=bill.bill_id
    ).all()

    return render_template(
        "view_bill.html",
        bill=bill,
        appointment=appointment,
        patient=patient,
        patient_user=patient_user,
        doctor=doctor,
        bill_items=bill_items
    )

# ==========================================
# BILLING REPORTS & COLLECTION ANALYTICS
# ==========================================

@main.route("/billing-reports")
@login_required
def billing_reports():

    role = (current_user.role or "").lower()

    if role not in ["billing", "admin"]:
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    period = request.args.get("period", "monthly").lower()

    today = date.today()

    if period == "daily":
        start_date = today
        end_date = today + timedelta(days=1)
        period_label = "Today"

    elif period == "weekly":
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=7)
        period_label = "This Week"

    elif period == "monthly":
        start_date = today.replace(day=1)

        if today.month == 12:
            end_date = date(today.year + 1, 1, 1)
        else:
            end_date = date(today.year, today.month + 1, 1)

        period_label = "This Month"

    elif period == "all":
        start_date = None
        end_date = None
        period_label = "All Time"

    else:
        period = "monthly"
        start_date = today.replace(day=1)

        if today.month == 12:
            end_date = date(today.year + 1, 1, 1)
        else:
            end_date = date(today.year, today.month + 1, 1)

        period_label = "This Month"

    # Paid bills for the selected period
    paid_query = Bill.query.filter_by(payment_status="Paid")

    if start_date:
        paid_query = paid_query.filter(
            Bill.payment_date >= datetime.combine(start_date, datetime.min.time()),
            Bill.payment_date < datetime.combine(end_date, datetime.min.time())
        )

    paid_bills = paid_query.order_by(Bill.payment_date.desc()).all()

    total_revenue = sum(
        (money(bill.total_amount) for bill in paid_bills),
        Decimal("0.00")
    )

    # Payment method breakdown
    cash_collection = Decimal("0.00")
    upi_collection = Decimal("0.00")
    card_collection = Decimal("0.00")

    for bill in paid_bills:
        amount = money(bill.total_amount)

        if bill.payment_method == "Cash":
            cash_collection += amount
        elif bill.payment_method == "UPI":
            upi_collection += amount
        elif bill.payment_method == "Card":
            card_collection += amount

    # Pending amount across all dates
    pending_bills = Bill.query.filter_by(
        payment_status="Pending"
    ).all()

    pending_amount = sum(
        (money(bill.total_amount) for bill in pending_bills),
        Decimal("0.00")
    )

    return render_template(
        "billing_reports.html",
        period=period,
        period_label=period_label,
        total_revenue=total_revenue,
        paid_count=len(paid_bills),
        pending_count=len(pending_bills),
        pending_amount=pending_amount,
        cash_collection=cash_collection,
        upi_collection=upi_collection,
        card_collection=card_collection,
        paid_bills=paid_bills
    )


# ==========================================
# EXPORT BILLING REPORT AS CSV
# ==========================================

@main.route("/billing-reports/export")
@login_required
def export_billing_report():

    role = (current_user.role or "").lower()

    if role not in ["billing", "admin"]:
        flash("Access denied.", "danger")
        return redirect(url_for("main.dashboard"))

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Bill ID",
        "Appointment ID",
        "Total Amount",
        "Payment Status",
        "Payment Method",
        "Payment Date"
    ])

    bills = Bill.query.order_by(Bill.bill_id.desc()).all()

    for bill in bills:
        writer.writerow([
            bill.bill_id,
            bill.appointment_id,
            str(money(bill.total_amount)),
            bill.payment_status or "Pending",
            bill.payment_method or "Not Recorded",
            bill.payment_date.strftime("%Y-%m-%d %H:%M:%S")
            if bill.payment_date else "Not Paid"
        ])

    response = make_response(output.getvalue())
    response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = (
        "attachment; filename=XYZ_Hospital_Billing_Report.csv"
    )

    return response
