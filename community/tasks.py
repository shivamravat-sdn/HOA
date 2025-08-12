import logging
from celery import shared_task
from django.core.mail import send_mail
from .models import BoardMember
from datetime import date, timedelta
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from HOA_Verified import settings

logger = logging.getLogger(__name__)

@shared_task
def send_certificate_expiry_email():
    try:
        expiry_targets =[date.today() + timedelta(days=30), date.today() + timedelta(days=10)]
        logger.info("Running send_certificate_expiry_email task")
        subject = "New State Mandate Alert - Action May Be Required"
        for expiry_target_date in expiry_targets:
            board_member = BoardMember.objects.filter(continuing_education=expiry_target_date).select_related('user')
            print(board_member)
            for member in board_member:
                recipient = member.user.email
                logger.info("Running send_certificate_expiry_email : %s", recipient)
                context = {
                    'user': member.user
                }

                html_content = render_to_string("Email-Template/certificate_expiry_notification.html", context)
                text_content = f"Dear {member.user.first_name}, your certification is expiring today."

                msg = EmailMultiAlternatives(subject, text_content, settings.DEFAULT_FROM_EMAIL, [recipient])
                msg.attach_alternative(html_content, "text/html")
                msg.send()
                logger.info("Certification expiry email sent to: %s", recipient)
        logger.info("send_certificate_expiry_email finish")
    except Exception as e:
        logger.exception("An error occurred while sending certification expiry emails: %s", str(e))
