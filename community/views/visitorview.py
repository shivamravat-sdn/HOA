
# Create your views here.
from rest_framework import status
from rest_framework.views import APIView
from ..serializers import CommunityVisitorDocumentSerializer, CommunityVisitorFactCheckSerializer
from HOA_Verified import utils, constants
from rest_framework.permissions import  AllowAny
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from rest_framework.permissions import IsAuthenticated, AllowAny
from ..models import CommunityVisitorDocument,CommunityInformation, CommunityVisitorFactCheck

class CommunityVisitorDocumentView(APIView):
    
    permission_classes = [AllowAny]
    
    @swagger_auto_schema(
        operation_description="Upload a document for community visitors.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'visitor_name': openapi.Schema(type=openapi.TYPE_STRING, description='Name of the visitor'),
                'document_file': openapi.Schema(type=openapi.TYPE_FILE, description='Document file to be uploaded'),
                'visit_date': openapi.Schema(type=openapi.TYPE_STRING, format=openapi.FORMAT_DATE, description='Date of the visit'),
            },
            required=['visitor_name', 'document_file', 'visit_date'],
        ),
        responses={
            201: openapi.Response(
                description="Document uploaded successfully.",
                schema=CommunityVisitorDocumentSerializer,
            ),
            400: "Invalid input data.",
            500: "Internal server error.",
        },
    )
    def post(self, request, *args, **kwargs):
        try:
            document_name = request.POST.get('document_name', None)
            community = request.POST.get('community', None)
            city = request.POST.get('city', None)
            visitor_file = request.FILES['visitor_file']
            
            community_obj = CommunityInformation.objects.get(id=community)
            
            CommunityVisitorDocument.objects.create(
                document_name=document_name,
                community=community_obj,
                city=city,
                visitor_file=visitor_file,
            )
            
            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_CREATED_SUCCESS"],
                data=None,
                status_code=status.HTTP_201_CREATED,
                api_status_code=status.HTTP_201_CREATED
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class CommunityVisitorFactCheckAdminView(APIView):
    permission_classes = [AllowAny]
    
    @swagger_auto_schema(
        operation_description="Create a new fact check for community visitors (admin-only).",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'fact_name': openapi.Schema(type=openapi.TYPE_STRING, description='Fact name or title'),
                'fact_details': openapi.Schema(type=openapi.TYPE_STRING, description='Detailed fact description'),
                'verified_by': openapi.Schema(type=openapi.TYPE_INTEGER, description='Admin user ID who verified the fact'),
            },
            required=['fact_name', 'fact_details', 'verified_by'],
        ),
        responses={
            201: openapi.Response(
                description="Fact check created successfully.",
                schema=CommunityVisitorFactCheckSerializer,
            ),
            400: "Invalid input data.",
            500: "Internal server error.",
        },
    )
    def post(self, request):
        try:
            """Create a new fact check (admin-only)."""
            community = request.POST.get('community', None)
            fact_check = request.POST.get('fact_check', None)
            
            community_obj = CommunityInformation.objects.get(id=community)
            
            CommunityVisitorFactCheck.objects.create(
                community = community_obj,
                fact_check=fact_check
            )
            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_CREATED_SUCCESS"],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_201_CREATED
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
