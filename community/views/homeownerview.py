# Create your views here.
from HOA_Verified import utils, constants
from authentication.models import Users, AssignedCommunity, TempEmailCommunity, Roles
from rest_framework import status
from rest_framework.views import APIView
from ..models import  CommunityInformation
from ..serializers import *
from HOA_Verified.settings import SITE_URL
from django.shortcuts import get_object_or_404
from rest_framework.exceptions import NotFound, ValidationError 
from rest_framework.permissions import IsAuthenticated
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from authentication.models import Users
from HOA_Verified.utils import paginate_with_fallback
class CustomPagination(PageNumberPagination):
    page_size = 10  # Default page size
    page_size_query_param = "page_size"
    max_page_size = 100

class AddMultipleHomeOwners(APIView):
    permission_classes = [IsAuthenticated]
    
    @swagger_auto_schema(
        operation_description="Add multiple homeowners to a community. If the user exists, assign them to the community; otherwise, create a temporary email entry.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'community_id': openapi.Schema(
                    type=openapi.TYPE_INTEGER,
                    description="ID of the community."
                ),
                'home_owners': openapi.Schema(
                    type=openapi.TYPE_ARRAY,
                    items=openapi.Items(type=openapi.TYPE_STRING),
                    description="List of homeowner emails."
                ),
            },
            required=['community_id', 'home_owners'],
        ),
        responses={
            201: openapi.Response(
                description="Homeowners successfully added or assigned.",
                examples={
                    "application/json": {
                        "message": "Homeowners added successfully.",
                        "data": None,
                        "status_code": 201,
                    }
                },
            ),
            400: openapi.Response(
                description="Error while adding homeowners.",
                examples={
                    "application/json": {
                        "message": "Error occurred.",
                        "errors": "Community not found.",
                        "status_code": 400,
                    }
                },
            ),
        },
    )
    def post(self, request):
        try:
            community_id = request.data.get('community_id')
            home_owner_emails = request.data.get('home_owners', [])
            
            community = CommunityInformation.objects.get(id=community_id)
            for home_owner_email in home_owner_emails:
                try:
                    home_owner_email = home_owner_email.lower()
                    if Users.objects.filter(email=home_owner_email).exists():
                        user=Users.objects.get(email=home_owner_email)
                        if not AssignedCommunity.objects.filter(community=community, user=user, is_deleted = False).exists():
                            AssignedCommunity.objects.create(community=community, user=user)
                            context_data={
                                "community_name" : community.community_name,
                                "first_name" : user.first_name,
                                "link" : f'{SITE_URL}/login'
                            }
                            utils.send_html_email.delay(
                                to_email= user.email,
                                template_name = "WELCOME_TO_HOA_VERIFIED",
                                context_data = context_data
                            )
                    else:
                        if not TempEmailCommunity.objects.filter(email=home_owner_email).exists():
                            TempEmailCommunity.objects.create(community=community, email=home_owner_email)
                            context_data={
                                    "community_name" : community.community_name,
                                    "first_name" : home_owner_email,
                                    "link" : f'{SITE_URL}/signupone'
                                }
                            utils.send_html_email.delay(
                                to_email= home_owner_email,
                                template_name = "WELCOME_TO_HOA_VERIFIED",
                                context_data = context_data
                            )
                except Exception as e:
                    print(str(e))
                    continue
                    
            return utils.success_response(
                message=constants.MESSAGES["HOME_OWNER_SAVE_SUCCESS"],
                data=None,
                status_code=status.HTTP_201_CREATED,
                api_status_code=status.HTTP_201_CREATED
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["HOME_OWNER_SAVE_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class HomeOwnersView(APIView):
    permission_classes = [IsAuthenticated] 
    
    @swagger_auto_schema(
        operation_description="Fetch all users with the 'Homeowner' role.",
        responses={
            200: openapi.Response(
                description="List of homeowners.",
                examples={
                    "application/json": {
                        "message": "Homeowners fetched successfully.",
                        "data": [{"id": 1, "email": "user@example.com", "role": "Homeowner"}],
                        "status_code": 200,
                    }
                },
            ),
            400: openapi.Response(
                description="Error while fetching homeowners.",
                examples={
                    "application/json": {
                        "message": "Error occurred.",
                        "errors": "Unexpected error.",
                        "status_code": 400,
                    }
                },
            ),
        },
    )
    def get(self, request, *args, **kwargs):
        try:
            home_owner_role = Roles.objects.get(role_name='Homeowner')
            home_owner_users = Users.objects.filter(role_id=home_owner_role) 
            seializer = UserSerializer(home_owner_users, many=True)
            return utils.success_response(
                        message=constants.MESSAGES['SUCCESS_FETCH_HOMEOWNERS'],
                        data=seializer.data,
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK
                    )
        except Exception as e:
            return utils.error_response(
                        message=constants.MESSAGES['ERROR_GENERAL'],
                        errors=str(e),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

class AssignUserToCommunityView(APIView):
    permission_classes = [IsAuthenticated] 
    
    @swagger_auto_schema(
        operation_description="Assign a user to a community.",
        request_body=AssignedCommunityCreateSerializer,
        responses={
            200: openapi.Response(
                description="User assigned successfully.",
                examples={
                    "application/json": {
                        "message": "User assigned successfully.",
                        "data": None,
                        "status_code": 200,
                    }
                },
            ),
            400: openapi.Response(
                description="Error during assignment.",
                examples={
                    "application/json": {
                        "message": "User already assigned.",
                        "errors": "Duplicate assignment.",
                        "status_code": 400,
                    }
                },
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = AssignedCommunityCreateSerializer(data=request.data)
        if serializer.is_valid():
            try:
                assigned_community = serializer.save()
                return utils.success_response(
                    message=constants.MESSAGES['SUCCESS_ASSIGN_USER'],
                    data=None,
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK
                )
            except Exception as e:
                return utils.error_response(
                message=constants.MESSAGES['ERROR_USER_ALREADY_ASSIGNED'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        else:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors="Invalid Serializer",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
            
    @swagger_auto_schema(
        operation_description="Fetch users assigned to a community.",
        manual_parameters=[
            openapi.Parameter(
                'community_id',
                openapi.IN_PATH,
                description="ID of the community.",
                type=openapi.TYPE_INTEGER,
                required=True,
            )
        ],
        responses={
            200: openapi.Response(
                description="Assigned users fetched successfully.",
                examples={
                    "application/json": {
                        "message": "Users fetched successfully.",
                        "data": [{"user_id": 1, "community": "Community Name"}],
                        "status_code": 200,
                    }
                },
            ),
            400: openapi.Response(
                description="Error while fetching users.",
            ),
        },
    )
    def get(self, request, community_id):
        try:
            assigned_communities = AssignedCommunity.objects.filter(community_id=community_id, is_deleted=False)
            serializer = AssignedCommunitySerializer(assigned_communities, many=True)
            return utils.success_response(
                    message=constants.MESSAGES['SUCCESS_FETCH_USER_DETAILS'],
                    data=serializer.data,
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK
                )
        except Exception as e:
                return utils.error_response(
                    message=constants.MESSAGES['ERROR_GENERAL'],
                    errors=str(e),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

class UnsignUserToCommunityView(APIView):
    permission_classes = [IsAuthenticated] 
    
    def post(self, request, id):
        try:
            temp_email_obj = TempEmailCommunity.objects.get(id = id)
            if temp_email_obj.is_assigned:
                comunity_obj = temp_email_obj.community
                user_obj = temp_email_obj.assigned_user

                AssignedCommunity.objects.filter(user_id=user_obj.id, community_id=comunity_obj.id).update(is_deleted=True)
                temp_email_obj.delete()
            else:
                temp_email_obj.delete()

            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_USER_REMOVED'],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK)
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    
    
    @swagger_auto_schema(
        operation_description="Unassign a user from a community.",
        manual_parameters=[
            openapi.Parameter(
                'id',
                openapi.IN_PATH,
                description="ID of the assigned community entry.",
                type=openapi.TYPE_INTEGER,
                required=True,
            )
        ],
        responses={
            200: openapi.Response(
                description="User unassigned successfully.",
                examples={
                    "application/json": {
                        "message": "User removed successfully.",
                        "status_code": 200,
                    }
                },
            ),
            400: openapi.Response(
                description="Error during unassignment.",
            ),
        },
    )

    def put(self, request, id):
        """
        This function is used to remove a user from a community.

        Parameters:
        request (Request): The request object containing the data for updating.
        id (int): The unique identifier of the AssignedCommunity instance to be updated.

        Returns:
        Response: A response object containing a success message and HTTP status code.
        """
        try:
            assigned_communities = AssignedCommunity.objects.get(id=id)
            assigned_communities.is_deleted = True
            assigned_communities.save()
            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_USER_REMOVED'],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class UserCommunitiesView(APIView):
    permission_classes = [IsAuthenticated] 
    
    @swagger_auto_schema(
        operation_description="Fetch communities assigned to a user.",
        manual_parameters=[
            openapi.Parameter(
                'id',
                openapi.IN_PATH,
                description="ID of the user.",
                type=openapi.TYPE_INTEGER,
                required=True,
            )
        ],
        responses={
            200: openapi.Response(
                description="Communities fetched successfully.",
                examples={
                    "application/json": {
                        "message": "Communities fetched successfully.",
                        "data": [
                            {
                                "community": {"id": 1, "name": "Community Name"},
                                "user": {"id": 1, "name": "User Name"},
                            }
                        ],
                        "status_code": 200,
                    }
                },
            ),
            400: openapi.Response(
                description="Error during fetch.",
            ),
        },
    )
    def get(self, request, id):
        try:
            user = get_object_or_404(Users, id=id)

            assigned_communities = AssignedCommunity.objects.filter(user=user, is_deleted=False)

            if not assigned_communities.exists():
                return utils.success_response(
                    message=constants.MESSAGES["NO_COMMUNITIES_ASSIGNED"],
                    data=[],
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK
                )

            community_data = []
            for assignment in assigned_communities:
                community_info = assignment.community
                community_serializer = CommunityInformationSerializer(community_info)
                user_serializer = UserSerializer(user)

                community_data.append({
                    "community": community_serializer.data,
                    "user": user_serializer.data
                })

            return utils.success_response(
                message=constants.MESSAGES["COMMUNITIES_FETCHED_SUCCESSFULLY"],
                data=community_data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )

        except ValidationError as e:
            return utils.error_response(
                message=constants.MESSAGES["INVALID_INPUT_DATA"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        except NotFound:
            return utils.error_response(
                message=constants.MESSAGES["USER_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["UNEXPECTED_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class CommunityHomeOwnersView(APIView):
    permission_classes = [IsAuthenticated] 
    def get(self, request, community_id):
        try:
            search_query = request.GET.get("search", "") 
            assigned_users = TempEmailCommunity.objects.filter(community_id=community_id)

            if search_query:
                assigned_users = assigned_users.filter(
                    Q(community__community_name__icontains=search_query) |  
                    Q(email__icontains=search_query)  
                )

            paginator = CustomPagination()
            paginated_users, fallback_used = paginate_with_fallback(assigned_users, request, paginator)

            if not paginated_users:
                return utils.success_response(
                    message=constants.MESSAGES["COMMUNITIES_FETCHED_SUCCESSFULLY"],
                    data={
                        "count": 0,
                        "has_next": False,
                        "has_previous": False,
                        "data": [],
                        "fallback_used": fallback_used,
                    },
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK,
                )

            serializer = TempEmailSerializer(paginated_users, many=True)

            return utils.success_response(
                message=constants.MESSAGES["COMMUNITIES_FETCHED_SUCCESSFULLY"],
                data={
                    "count": paginator.page.paginator.count,
                    "has_next": paginator.page.has_next(),
                    "has_previous": paginator.page.has_previous(),
                    "data": serializer.data,
                    "fallback_used": fallback_used,
                },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )

        except Exception as e:
            print("Error occurred:", str(e))  # Debugging
            return utils.error_response(
                message=constants.MESSAGES.get("UNEXPECTED_ERROR", "An unexpected error occurred."),
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
