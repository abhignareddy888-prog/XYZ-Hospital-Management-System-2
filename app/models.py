
from flask_login import UserMixin
from app import db


# ==========================================
# USER MODEL
# ==========================================

class User(UserMixin, db.Model):
    __tablename__ = "users"

    user_id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    is_active = db.Column(db.Boolean, default=True)

    def get_id(self):
        return str(self.user_id)


# ==========================================
# PATIENT MODEL
# ==========================================

class Patient(db.Model):
    __tablename__ = "patients"

    patient_id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        unique=True,
        nullable=False
    )

    age = db.Column(db.Integer)
    gender = db.Column(db.String(20))
    contact_number = db.Column(db.String(20))
    address = db.Column(db.Text)


# ==========================================
# DOCTOR MODEL
# ==========================================

class Doctor(db.Model):
    __tablename__ = "doctors"

    doctor_id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.user_id"),
        unique=True
    )

    name = db.Column(db.String(120), nullable=False)
    specialization = db.Column(db.String(100), nullable=False)
    contact_number = db.Column(db.String(20))
    consultation_fee = db.Column(db.Numeric(10, 2), nullable=False)
    is_available = db.Column(db.Boolean, default=True)


# ==========================================
# APPOINTMENT MODEL
# ==========================================

class Appointment(db.Model):
    __tablename__ = "appointments"

    appointment_id = db.Column(db.Integer, primary_key=True)

    patient_id = db.Column(
        db.Integer,
        db.ForeignKey("patients.patient_id"),
        nullable=False
    )

    doctor_id = db.Column(
        db.Integer,
        db.ForeignKey("doctors.doctor_id"),
        nullable=False
    )

    appointment_date = db.Column(db.Date, nullable=False)
    time_slot = db.Column(db.Time, nullable=False)

    status = db.Column(db.String(20), default="Pending")

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    patient = db.relationship("Patient", backref="appointments")
    doctor = db.relationship("Doctor", backref="appointments")

    prescription = db.relationship(
        "Prescription",
        back_populates="appointment",
        uselist=False
    )

    bill = db.relationship(
        "Bill",
        back_populates="appointment",
        uselist=False
    )


# ==========================================
# PRESCRIPTION MODEL
# ==========================================

class Prescription(db.Model):
    __tablename__ = "prescriptions"

    prescription_id = db.Column(
        db.Integer,
        primary_key=True
    )

    appointment_id = db.Column(
        db.Integer,
        db.ForeignKey("appointments.appointment_id"),
        unique=True,
        nullable=False
    )

    prescription_date = db.Column(db.Date)
    diagnosis = db.Column(db.Text, nullable=False)

    appointment = db.relationship(
        "Appointment",
        back_populates="prescription"
    )

    items = db.relationship(
        "PrescriptionItem",
        back_populates="prescription"
    )


# ==========================================
# MEDICINE MODEL
# ==========================================

class Medicine(db.Model):
    __tablename__ = "medicines"

    medicine_id = db.Column(
        db.Integer,
        primary_key=True
    )

    medicine_name = db.Column(
        db.String,
        nullable=False
    )

    dosage = db.Column(db.String)

    stock_quantity = db.Column(
        db.Integer,
        nullable=False
    )

    unit_price = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    expiry_date = db.Column(db.Date)

    is_active = db.Column(
        db.Boolean,
        default=True
    )

    prescription_items = db.relationship(
        "PrescriptionItem",
        back_populates="medicine"
    )


# ==========================================
# PRESCRIPTION ITEMS MODEL
# ==========================================

class PrescriptionItem(db.Model):
    __tablename__ = "prescription_items"

    item_id = db.Column(
        db.Integer,
        primary_key=True
    )

    prescription_id = db.Column(
        db.Integer,
        db.ForeignKey("prescriptions.prescription_id"),
        nullable=False
    )

    medicine_id = db.Column(
        db.Integer,
        db.ForeignKey("medicines.medicine_id"),
        nullable=False
    )

    dosage = db.Column(db.String, nullable=False)
    duration = db.Column(db.String, nullable=False)
    quantity = db.Column(db.Integer, nullable=False)

    dispense_status = db.Column(
        db.String(20),
        default="Pending"
    )

    prescription = db.relationship(
        "Prescription",
        back_populates="items"
    )

    medicine = db.relationship(
        "Medicine",
        back_populates="prescription_items"
    )


# ==========================================
# BILL MODEL
# ==========================================

class Bill(db.Model):
    __tablename__ = "bills"

    bill_id = db.Column(
        db.Integer,
        primary_key=True
    )

    appointment_id = db.Column(
        db.Integer,
        db.ForeignKey("appointments.appointment_id"),
        unique=True,
        nullable=False
    )

    total_amount = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    payment_date = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))

    payment_status = db.Column(
        db.String(50),
        default="Pending"
    )

    created_at = db.Column(
        db.DateTime,
        server_default=db.func.now()
    )

    appointment = db.relationship(
        "Appointment",
        back_populates="bill"
    )

    items = db.relationship(
        "BillItem",
        back_populates="bill"
    )


# ==========================================
# BILL ITEMS MODEL
# ==========================================

class BillItem(db.Model):
    __tablename__ = "bill_items"

    bill_item_id = db.Column(
        db.Integer,
        primary_key=True
    )

    bill_id = db.Column(
        db.Integer,
        db.ForeignKey("bills.bill_id"),
        nullable=False
    )

    description = db.Column(
        db.String,
        nullable=False
    )

    quantity = db.Column(
        db.Integer,
        nullable=False
    )

    unit_price = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    subtotal = db.Column(
        db.Numeric(10, 2),
        nullable=False
    )

    bill = db.relationship(
        "Bill",
        back_populates="items"
    )
