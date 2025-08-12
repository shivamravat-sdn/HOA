from rest_framework.views import APIView
from rest_framework import status
from django.conf import settings
from HOA_Verified import utils, constants

class ContactUsView(APIView):
    """
    A view to handle "Contact Us" form submissions.
    This view handles receiving user inputs (name, email, subject, message) and sends
    an email to the admin using the provided information.
    """
    def post(self, request):
        """
        Handles POST requests to the "Contact Us" endpoint.
        
        Extracts user input from the request and attempts to send an email to the admin.
        It validates required fields and sends an email asynchronously using a background task.
        """
        try:
            # Extract fields from the request
            name = request.data.get('name')
            email = request.data.get('email')
            telephone = request.data.get('telephone', None)
            subject = request.data.get('subject')
            message = request.data.get('message')
            template_name = "CONTACT_US"

            context_data = {
                'name': name,
                'email': email,
                'subject': subject,
                'body': message,
                'telephone': telephone,
            }

            # Check if required fields are provided
            if not name or not email or not subject or not message:
                return utils.error_response(
                    message=constants.MESSAGES["ERROR_GENERAL"],
                    errors="Missing required fields.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Send the email asynchronously using background task
            utils.send_html_email.delay(to_email=settings.EMAIL_HOST_USER, template_name=template_name, context_data=context_data)

            # Respond with a success message
            return utils.success_response(
                message=constants.MESSAGES["EMAIL_SENT_SUCCESS"],
                data=None,
                status_code=status.HTTP_201_CREATED,
                api_status_code=status.HTTP_201_CREATED
            )

        except KeyError as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=f"Missing key in request data: {str(e)}",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
