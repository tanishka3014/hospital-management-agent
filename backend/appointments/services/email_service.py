
import logging
import os
import smtplib

from email.message import EmailMessage
from pathlib import Path
from dotenv import dotenv_values

logger = logging.getLogger(__name__)

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# Read SMTP settings from the patient authentication module.
PATIENT_ENV = PROJECT_ROOT / "patient-auth" / "backend" / ".env"
SMTP_CONFIG = dotenv_values(PATIENT_ENV)


def send_appointment_confirmation(appointment, patient):
    """
    Send appointment confirmation email.
    Email failure does not cancel an already committed appointment.
    """

    smtp_host = os.getenv(
        "SMTP_HOST",
        SMTP_CONFIG.get("SMTP_HOST", "smtp.gmail.com")
    )

    smtp_port = int(os.getenv(
        "SMTP_PORT",
        SMTP_CONFIG.get("SMTP_PORT", "465")
    ))

    smtp_username = os.getenv(
        "SMTP_USERNAME",
        SMTP_CONFIG.get("SMTP_USERNAME", "")
    ).strip()

    smtp_password = os.getenv(
        "SMTP_PASSWORD",
        SMTP_CONFIG.get("SMTP_PASSWORD", "")
    ).strip()

    email_from = os.getenv(
        "EMAIL_FROM",
        SMTP_CONFIG.get("EMAIL_FROM") or smtp_username
    ).strip()

    recipient = patient.get("email")

    if not all([smtp_host, smtp_username, smtp_password, email_from]):
        logger.warning("Appointment email not sent: SMTP settings incomplete.")
        return False

    if not recipient:
        logger.warning("Appointment email not sent: patient email unavailable.")
        return False

    message = EmailMessage()

    message["Subject"] = (
        f"Appointment Confirmed - {appointment['appointment_id']}"
    )

    message["From"] = email_from
    message["To"] = recipient

    message.set_content(
        f"""
Hello {patient['name']},

Your appointment has been successfully booked with CareConnect.

APPOINTMENT DETAILS
--------------------------------

Appointment ID: {appointment['appointment_id']}

Patient Name: {appointment['patient_full_name']}

Doctor Name: {appointment['doctor_full_name']}

Speciality: {appointment['speciality']}

Qualification: {appointment['qualification']}

Hospital Branch: {appointment['branch_name']}

Appointment Date: {appointment['appointment_date']}

Appointment Time: {appointment['appointment_time']}

Consultation Fee: INR {appointment['consultation_fee_inr']}

Appointment Status: {appointment['appointment_status']}

--------------------------------

Please arrive a little before your scheduled appointment.

Thank you for choosing CareConnect.

Regards,
CareConnect Hospital Team
"""
    )

    try:
        with smtplib.SMTP_SSL(
            smtp_host,
            smtp_port,
            timeout=30
        ) as server:

            server.login(
                smtp_username,
                smtp_password
            )

            server.send_message(message)

        logger.info(
            "Appointment confirmation email sent to %s",
            recipient
        )

        return True

    except Exception:
        logger.exception(
            "Could not send appointment email to %s",
            recipient
        )

        return False
