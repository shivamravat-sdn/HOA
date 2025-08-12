from rest_framework import status, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth import authenticate
from django.utils.timezone import now
from authentication.models import OTP, Roles, TempEmailCommunity, Users
from ..serializers import (
    UserSerializer,
    LoginSerializer,
    ForgotPasswordOtpSerializer,
    ResetPasswordSerializer,
    RoleSerializer,
    
)
from community.models import CommunityInformation, RelatorSubscriber, VendorSubscriber
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser
import random
from django.core.mail import send_mail
from HOA_Verified import constants, settings, utils
from django.contrib.auth.hashers import check_password
from datetime import datetime, timedelta
from django.contrib.auth.hashers import make_password
import logging
from rest_framework_simplejwt.tokens import RefreshToken
from drf_yasg.utils import swagger_auto_schema
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q



logger = logging.getLogger(__name__)

class CustomPagination(PageNumberPagination):
    page_size = 10  # Default page size
    page_size_query_param = 'page_size'
    max_page_size = 100
    

class RegisterUser(APIView):
    """
    API View for user registration.

    This endpoint allows users to register by providing necessary details.
    On successful registration, the user details are returned along with a success message.
    Validation errors or unexpected exceptions are also handled, and appropriate error responses are returned.

    Methods:
        post: Handles POST requests for user registration.
    """
    @swagger_auto_schema(request_body=UserSerializer)
    def post(self, request):
        try:
            serializer = UserSerializer(data=request.data)
            if serializer.is_valid():
                user = serializer.save()
                
                TempEmailCommunity.objects.filter(email=user.email).update(is_assigned=True)
                data = {
                    "id": user.id,
                    "email": user.email,
                    "image_url": user.image.url if user.image else None,
                }

                return utils.success_response(
                    message=constants.MESSAGES["OTP_SEND"],
                    data=data,
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK,
                )

            return utils.error_response(
                message=constants.MESSAGES["VALIDATION_FAILED"],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["USER_REGISTRATION_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class LoginUser(APIView):
    def post(self, request):
        """
        Handle POST request for user login.

        Args:
            request (Request): The HTTP request object containing login credentials.

        Returns:
            Response: A JSON response with a success or error message and user details if applicable.
        """
        try:
            serializer = LoginSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data["email"].lower()
                password = serializer.validated_data["password"]

                # Check if the user exists and is inactive
                try:
                    user = Users.objects.get(email=email)
                    if not user.is_active:
                        return utils.error_response(
                            message=constants.MESSAGES["ACCOUNT_INACTIVE"],
                            errors=None,
                            status_code=status.HTTP_403_FORBIDDEN,
                            api_status_code=status.HTTP_403_FORBIDDEN,
                        )
                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES["INVALID_CREDENTIALS"],
                        errors=None,
                        status_code=status.HTTP_400_BAD_REQUEST,
                        api_status_code=status.HTTP_400_BAD_REQUEST,
                    )

                # Authenticate the user using Django's authenticate method
                user = authenticate(request, username=email, password=password)

                if user:
                    user_role = user.get_role

                    # Restrict Super Admin login
                    if user_role == "Super Admin":
                        return utils.error_response(
                            message=constants.MESSAGES["SUPER_ADMIN_LOGIN_DENIED"],
                            errors=None,
                            status_code=status.HTTP_400_BAD_REQUEST,
                            api_status_code=status.HTTP_400_BAD_REQUEST,
                        )

                    first_name = user.first_name
                    last_name = user.last_name
                    role_name = user.role_id.role_name
                    realtor_code = user.realtor_code if user.realtor_code else None
                    sub_vendor_type = user.sub_vendor.sub_vendor_type if user.role_id.role_name == "Vendor" and user.sub_vendor else None


                    # Generate tokens for the authenticated user
                    refresh = RefreshToken.for_user(user)
                    data = {
                        "user_id": user.id,
                        "user_type": role_name,
                        "first_name": first_name,
                        "last_name": last_name,
                        "realtor_code":realtor_code,
                        "sub_vendor_type":sub_vendor_type,
                        "token": {
                            "refresh": str(refresh),
                            "access": str(refresh.access_token),
                        },
                    }
                    return utils.success_response(
                        message=constants.MESSAGES["LOGIN_SUCCESS"],
                        data=data,
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )

            return utils.error_response(
                message=constants.MESSAGES["VALIDATION_FAILED"],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            logger.error(f"An unexpected error occurred: {str(e)}")
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class SuperUserLogin(APIView):
    """
    API View for Super Admin login.

    Methods:
        post: Handles POST requests for Super Admin authentication.
    """

    def post(self, request):
        """
        Handle POST request for Super Admin login.

        Args:
            request (Request): The HTTP request object containing login credentials.

        Returns:
            Response: A JSON response with a success or error message and user details if applicable.
        """
        try:
            serializer = LoginSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data["email"]
                password = serializer.validated_data["password"]

                try:
                    # Fetch the user based on the email
                    user = Users.objects.get(email=email)
                    user_role = user.get_role

                    if user_role == "Super Admin":
                        first_name = user.first_name
                        last_name = user.last_name
                        role_name = user.role_id.role_name

                        # Verify the password using Django's check_password method
                        if check_password(password, user.password):
                            refresh = RefreshToken.for_user(user)
                            data = {
                                "user_id": user.id,
                                "user_type": role_name,
                                "first_name": first_name,
                                "last_name": last_name,
                                "token": {
                                    "refresh": str(refresh),
                                    "access": str(refresh.access_token),
                                },
                            }
                            return utils.success_response(
                                message=constants.MESSAGES["SUPER_ADMIN_LOGIN_SUCCESS"],
                                data=data,
                                status_code=status.HTTP_200_OK,
                                api_status_code=status.HTTP_200_OK,
                            )
                        return utils.error_response(
                            message=constants.MESSAGES["INVALID_CREDENTIALS"],
                            errors=None,
                            status_code=status.HTTP_400_BAD_REQUEST,
                            api_status_code=status.HTTP_400_BAD_REQUEST,
                        )

                    return utils.error_response(
                        message=constants.MESSAGES["ONLY_SUPER_ADMIN_ALLOWED"],
                        errors=None,
                        status_code=status.HTTP_400_BAD_REQUEST,
                        api_status_code=status.HTTP_400_BAD_REQUEST,
                    )

                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES["INVALID_CREDENTIALS"],
                        errors=None,
                        status_code=status.HTTP_400_BAD_REQUEST,
                        api_status_code=status.HTTP_400_BAD_REQUEST,
                    )

            return utils.error_response(
                message=constants.MESSAGES["VALIDATION_FAILED"],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            logger.error(f"An unexpected error occurred: {str(e)}")
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class ForgotPasswordView(APIView):
    """
    API View for initiating the password reset process by sending an OTP to the user's email.

    Methods:
        post: Handles POST requests to send OTP for password reset.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        """
        Handle POST request for sending OTP for password reset.

        Args:
            request (Request): The HTTP request object containing the email.

        Returns:
            Response: A JSON response with the OTP sent message or error.
        """
        try:
            
            email = request.data.get("email")
          
            user = Users.objects.get(email=email)

            # Generate a 4-digit OTP and save it
            otp_instance, validity_minutes = OTP.generate_otp(user, 'forget_password')
            template_name = "FORGOT_PASSWORD_OTP"
            context_data = {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'otp': otp_instance.otp,
                'validity': validity_minutes,
            }

            utils.send_html_email.delay(to_email=user.email, template_name=template_name, context_data=context_data)
        
            return utils.success_response(
                message=constants.MESSAGES["OTP_SENT_SUCCESS"],
                data={
                "user_id": user.id,
                "email" : user.email
                },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Users.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["USER_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
                api_status_code=status.HTTP_404_NOT_FOUND,
            )
            
        except Exception as e:
            # Handle unexpected exceptions
            return utils.error_response(
                message=constants.MESSAGES["PROCESSING_REQUEST_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class ForgotPasswordOtpView(APIView):
    """
    API View for verifying OTP during the password reset process.

    Methods:
        post: Handles POST requests to verify the OTP.
    """

    permission_classes = [AllowAny]
    @swagger_auto_schema(request_body=ForgotPasswordOtpSerializer)

    def post(self, request):
        """
        Handle POST request for verifying OTP for password reset.

        Args:
            request (Request): The HTTP request object containing email and OTP.

        Returns:
            Response: A JSON response indicating the result of OTP verification.
        """
        try:
            serializer = ForgotPasswordOtpSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data["email"]
                otp = serializer.validated_data["otp"]

                try:
                    # Retrieve the user based on the provided email
                    user = Users.objects.get(email=email)

                    # Check if OTP matches
                    if user.otp == str(otp):
                        return utils.success_response(
                            message=constants.MESSAGES["OTP_VERIFIED_SUCCESS"],
                            data={"email": email},
                            status_code=status.HTTP_200_OK,
                            api_status_code=status.HTTP_200_OK,
                        )
                    else:
                        return utils.error_response(
                            message=constants.MESSAGES["INVALID_OTP"],
                            errors={"email": email, "otp": otp},
                            status_code=status.HTTP_400_BAD_REQUEST,
                            api_status_code=status.HTTP_400_BAD_REQUEST,
                        )

                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES["USER_NOT_FOUND"],
                        errors={"email": email},
                        status_code=status.HTTP_404_NOT_FOUND,
                        api_status_code=status.HTTP_404_NOT_FOUND,
                    )

            # Validation errors
            return utils.error_response(
                message=constants.MESSAGES["VALIDATION_FAILED"],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_401_UNAUTHORIZED,
            )

        except Exception as e:
            # Handle unexpected exceptions
            return utils.error_response(
                message=constants.MESSAGES["PROCESSING_REQUEST_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class ResetPasswordView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        """
        Handle POST request to reset a user's password.

        Args:
            request (Request): The HTTP request object containing email and new password.

        Returns:
            Response: A JSON response indicating the result of the password reset.
        """
        try:
            serializer = ResetPasswordSerializer(data=request.data)
            if serializer.is_valid():
                email = serializer.validated_data["email"]
                new_password = serializer.validated_data["new_password"]

                try:
                    user = Users.objects.get(email=email)
                    user.set_password(new_password) 
                    user.save()

                    return utils.success_response(
                        message=constants.MESSAGES["PASSWORD_RESET_SUCCESS"],
                        data={"email": email},
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )

                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES["USER_NOT_FOUND"],
                        errors={"email": email},
                        status_code=status.HTTP_404_NOT_FOUND,
                        api_status_code=status.HTTP_404_NOT_FOUND,
                    )

            # Validation errors
            return utils.error_response(
                message=constants.MESSAGES["PROCESSING_REQUEST_ERROR"],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_401_UNAUTHORIZED,
            )

        except Exception as e:
            # Handle unexpected exceptions
            return utils.error_response(
                message=constants.MESSAGES["PROCESSING_REQUEST_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class RolesListView(APIView):
    """
    API View for retrieving roles for non-super admin users.

    Methods:
        get: Fetches a list of roles excluding super admin.
    """

    def get(self, request):
        """
        Handle GET request to fetch the roles.

        Args:
            request (Request): The HTTP request object.

        Returns:
            Response: A JSON response containing the roles or error message.
        """
        try:
            roles = Roles.objects.filter(is_super_admin=False)
            serializer = RoleSerializer(roles, many=True)

            if roles.exists():
                return utils.success_response(
                    message=constants.MESSAGES["ROLES_RETRIEVED_SUCCESS"],
                    data=serializer.data,
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK,
                )
            else:
                return utils.error_response(
                    message=constants.MESSAGES["NO_ROLES_FOUND"],
                    errors={},
                    status_code=status.HTTP_404_NOT_FOUND,
                    api_status_code=status.HTTP_404_NOT_FOUND,
                )

        except Exception as e:
            # Handle unexpected exceptions
            return utils.error_response(
                message=constants.MESSAGES["ROLES_RETRIEVAL_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class VerifyEmailOtpView(APIView):
    """
    API View for verifying email OTP.
    """

    def post(self, request):
        """
        Handle POST request to send an OTP for email verification.

        Args:
            request (Request): The HTTP request object containing the email.

        Returns:
            Response: A JSON response with the OTP and email information.
        """
        try:
            email = request.data.get("email")

            if not email:
                return utils.error_response(
                    message="Email is required",
                    errors={"email": "Email field is empty."},
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )

            otp = random.randint(1000, 9999)
            send_mail(
                subject="Verify Email OTP",
                message=f"Your OTP for email verification is: {otp}",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
            )

            data = {"email": email, "otp": otp}
            return utils.success_response(
                message=constants.MESSAGES["OTP_SENT_SUCCESS"],
                data=data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["OTP_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class UserView(APIView):
    """
    API View for fetching user profile by user ID.
    """
    
    permission_classes = [IsAuthenticated] 

    def get(self, request, *args, **kwargs):


        """
        Handle GET request to fetch user profile details.

        Args:
            request (Request): The HTTP request object.
            kwargs (dict): Contains the user ID.

        Returns:
            Response: A JSON response containing the user profile or error message.
        """
        user_id = kwargs.get("id")

        try:
            # Fetch user details by user ID
            user_details = Users.objects.get(id=user_id)
            serializer = UserSerializer(user_details)

            return utils.success_response(
                message=constants.MESSAGES["USER_PROFILE_FETCH_SUCCESS"],
                data=serializer.data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Users.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["USER_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
                api_status_code=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["USER_PROFILE_FETCH_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )


    def put(self, request, *args, **kwargs):
        """
        Handle PUT request to update a user's information.

        Args:
            request (Request): The HTTP request object containing user update data.
            *args: Additional positional arguments.
            **kwargs: Additional keyword arguments, such as the user ID.

        """
        try:
            user_id = self.kwargs.get("id")
            user = Users.objects.get(id=user_id)
            serializer = UserSerializer(user, data=request.data, partial=True)
            if serializer.is_valid():
                serializer.save()
                return utils.success_response(
                    message=constants.MESSAGES["USER_UPDATE_SUCCESS"],
                    data=serializer.data,
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK,
                )
            else:
                return utils.error_response(
                    message=constants.MESSAGES["USER_UPDATE_ERROR"],
                    errors=serializer.errors,
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )

        except Users.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["USER_NOT_FOUND"],
                errors=None,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["USER_UPDATE_ERROR"],
                errors=str(e),
                status=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class VerifyOTPAPIView(APIView):
    def post(self, request):
            otp = request.data.get("otp")
            otp_type = request.data.get("otp_type")
            user_id = request.data.get('user_id')
            
            
            if not otp or not otp_type:
                return utils.error_response(
                    message=constants.MESSAGES["OTP_REQUIRED"],
                    errors="OTP or otp_type field is empty.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )
        # try:
            user = Users.objects.get(id=user_id)
            otp_instance = OTP.objects.get(user=user, otp=otp, otp_type=otp_type, is_expired=False)
            if otp_instance.expires_at > now():
                otp_instance.is_expired = True
                otp_instance.save()
                
                if otp_type == 'email_verification':
                    user.is_email_verified = True
                    user.is_active = True
                    user.save()
                    context_data = {'first_name': user.first_name,}
                    
                    utils.send_html_email.delay(
                        to_email = user.email,
                        template_name = 'REGISTRATION_SUCCESSFUL',
                        context_data = context_data
                    )
                    
                    
                elif otp_type == 'mobile_verification':
                    user.is_phone_verified = True
                    user.save()
                
                data = {
                    "id": user.id,
                    "email": user.email,
                    "image_url": user.image.url if user.image else None,
                }
                return utils.success_response(
                    message=constants.MESSAGES["OTP_VERIFIED_SUCCESS"],
                    data=data,
                    status_code=status.HTTP_200_OK)
            else:
                return utils.error_response(
                    message=constants.MESSAGES["OTP_EXPIRED"],
                    errors=None,
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST)
        # except Exception as e:
        #     return utils.error_response(
        #         message=constants.MESSAGES["OTP_VERIFICATION_ERROR"],
        #         errors=str(e),
        #         status_code=status.HTTP_400_BAD_REQUEST,
        #         api_status_code=status.HTTP_400_BAD_REQUEST)

class ResendOTPView(APIView):
    """Resends an OTP to a user.

    Marks the existing OTP as expired and sends a new OTP to the user's email.
    """
    def post(self, request):
        """Handles the POST request for resending OTPs.

        Args:
            self: Instance of the class.
            request (HttpRequest): The incoming request object.

        Returns:
            Response: A success or error response depending on the outcome.

        Raises:
            Exception: If there's an error during processing, like user not found or OTP issues.
        """
        try:
            user_id = request.data.get('user_id')
            otp_type = request.data.get('otp_type')

            if not user_id or not otp_type:
                return utils.error_response(
                    message=constants.MESSAGES["EMAIL_OTP_REQUIRED"],
                    errors="Email or otp_type field is empty.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )

            user = Users.objects.get(id=user_id)
            OTP.objects.filter(user=user, otp_type=otp_type, is_expired=False).update(is_expired=True)

            otp_instance, validity_minutes = OTP.generate_otp(user, otp_type)
            if otp_type == 'email_verification':
                template_name = 'EMAIL_VERIFICATION_OTP'
            elif otp_type == 'forget_password':
                template_name = 'FORGOT_PASSWORD_OTP'
                
            context_data = {
                'first_name': user.first_name,
                'last_name': user.last_name,
                'otp': otp_instance.otp,
                'validity': validity_minutes,
            }
        
            utils.send_html_email.delay(to_email = user.email,template_name=template_name,  context_data=context_data)
            return utils.success_response(
                message=constants.MESSAGES["OTP_RESENT_SUCCESS"],
                data={'otp':otp_instance.otp},
                status_code=status.HTTP_200_OK)
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["OTP_RESEND_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST)

class UserManagementAPIView(APIView):
    """API for managing user data.

    This API provides endpoints for creating a new user, retrieving user details, updating user information,
    and deleting a user.
    """

    permission_classes = [IsAuthenticated, IsAdminUser]

    def get(self, request):
        """Handles GET requests for retrieving user data.

        Args:
            self: Instance of the class.
            request (HttpRequest): The incoming request object.

        Returns:
            Response: A success or error response depending on the outcome.

        Raises:
            Exception: If there's an error during processing, like user not found.
        """
        try:
            search_query = request.GET.get('search', '')  # Get search parameter
            users = Users.objects.filter(is_superuser=False)
            
            if search_query:
                users = users.filter(
                   Q(first_name__icontains=search_query) |
                   Q(last_name__icontains=search_query) | 
                   Q(email__icontains=search_query) | 
                   Q(role_id__role_name__icontains=search_query)
                )
            
            paginator = CustomPagination()
            paginated_communities = paginator.paginate_queryset(users, request)
            serializer = UserSerializer(paginated_communities, many=True)
         
            
            return utils.success_response(
                message=constants.MESSAGES["SUCCESS_FETCH"],
                data={
                "count": paginator.page.paginator.count,
                "has_next": paginator.page.has_next(),
                "has_previous": paginator.page.has_previous(),
                "data": serializer.data
               },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["USER_FETCH_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

    def put(self, request):
        """Handles PUT requests for updating user status.

        Args:
            self: Instance of the class.
            request (HttpRequest): The incoming request object containing user status data.
        """
        try:
            user = request.data.get('user_id')
            user_status = request.data.get('status')
            is_super_subscribed = request.data.get('is_super_subscribed', None)
            
            if user is None or user_status is None:
                return utils.error_response(
                    message=constants.MESSAGES["USER_STATUS_REQUIRED"],
                    errors="User ID or status field is empty.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )
            
            # Convert status to boolean if it's a string representation
            if isinstance(user_status, str):
                user_status = user_status.lower() == "true"

            if isinstance(is_super_subscribed, str):
                is_super_subscribed = is_super_subscribed.lower() == "true"

            # Ensure status is a valid boolean value
            if not isinstance(user_status, bool):
                return utils.error_response(
                    message=constants.MESSAGES["INVALID_STATUS"],
                    errors="Status must be a boolean value (true or false).",
                    status_code=status.HTTP_400_BAD_REQUEST,
                    api_status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Fetch user
            user = Users.objects.get(id=user, is_superuser=False)
            user.is_active = user_status

            # **Check if user role is "Realtor"**
            if user.role_id.role_name.lower() == "realtor" and is_super_subscribed is False:
                community_ids = RelatorSubscriber.objects.filter(
                    user=user, payment_status="trial"
                ).values_list("community_id", flat=True)

                CommunityInformation.objects.filter(id__in=community_ids).update(is_relator_subscribed=False, realtor_id=None)

                RelatorSubscriber.objects.filter(user=user, payment_status="trial").delete()

                VendorSubscriber.objects.filter(user=user, payment_status="trial").delete()

            elif user.role_id.role_name.lower() == "vendor" and is_super_subscribed is False:
                VendorSubscriber.objects.filter(
                    user=user, payment_status="trial"
                ).values_list("city_id",flat=True)    

                VendorSubscriber.objects.filter(user=user, payment_status="trial").delete()

            # **Update is_super_subscribed status if provided**
            if is_super_subscribed is not None:
                user.is_super_subscribed = is_super_subscribed
            
            user.save()
        
            return utils.success_response(
                message=constants.MESSAGES["SUCCESS_STATUS_UPDATE"],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )
        except Users.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["USER_NOT_FOUND"],
                errors=f"No user found with id {user}.",
                status_code=status.HTTP_404_NOT_FOUND,
                api_status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["USER_STATUS_UPDATE_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
                api_status_code=status.HTTP_400_BAD_REQUEST,
            )

class UserProfileView(APIView):
    def get(self, request, realtor_code):
        try:
            # Fetch the user profile based on the unique_code
            profile = Users.objects.get(realtor_code=realtor_code)
            
            # Generate the URL for the profile
            profile_url = f"{settings.SITE_URL}/auth/webcard/{realtor_code}"

            # Return profile details with the generated link
            serializer = UserSerializer(profile)
            return Response({
                "profile_url": profile_url,
                **serializer.data,
            }, status=status.HTTP_200_OK)
        except Users.DoesNotExist:
            return Response({"detail": "User not found"}, status=status.HTTP_404_NOT_FOUND)
