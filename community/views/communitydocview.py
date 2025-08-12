# Create your views here.
from datetime import datetime
import json
import logging

from django.utils import timezone
from django.shortcuts import get_object_or_404
from authentication.models import Users
from rest_framework import status
from rest_framework.views import APIView

from community.serializers import CommunityDocSerializer, DocTypeSerializer
from ..models import CommunityDoc, CommunityInformation, DocType
import fitz
import requests
from HOA_Verified import utils, constants, settings
from HOA_Verified.utils import  call_external_api, create_private_documents_task
from rest_framework.permissions import IsAuthenticated, AllowAny
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi
from celery import chain
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
import pytesseract
from pdf2image import convert_from_bytes
import io
import requests
from django.db import transaction
from dateutil.parser import parse as parse_date
from datetime import datetime


logger = logging.getLogger(__name__)

API_TOKEN = f"Bearer {settings.AI_TOKEN}"
HEADERS = {"Authorization": API_TOKEN, "Content-Type": "application/json"}
class CustomPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class CommunityDocCreationAPIView(APIView):
    permission_classes = [IsAuthenticated] 
    
    def extract_text_from_pdf(self, pdf_file):
        """
        Extracts text from the PDF file using PyMuPDF (fitz).
        Uses OCR (Tesseract) if the text extraction fails.
        """
        pdf_text = ""
        try:
            if isinstance(pdf_file, str):
                doc = fitz.open(pdf_file)  
            else:
                doc = fitz.open(stream=pdf_file.read(), filetype="pdf")
 
            for page_num in range(doc.page_count):
                page = doc[page_num]
                text = page.get_text()
                if text.strip():
                    pdf_text += text
                else:
                    # If no text is extracted, use OCR
                    image = convert_from_bytes(pdf_file.read())[page_num]
                    pdf_text += pytesseract.image_to_string(image)
        except Exception as e:
            raise ValueError(f"Error extracting text from PDF: {str(e)}")
        finally:
            if 'doc' in locals():
                doc.close()

        return pdf_text

    def get_permissions(self):
        """
        Override permissions for specific methods.
        """
        access = self.request.GET.get('access', 'private').lower()
        
        if access == "public":
            return [AllowAny()]
        return [permission() for permission in self.permission_classes]
    
    @swagger_auto_schema(
        operation_description="Retrieve all community documents.",
        responses={
            200: openapi.Response(
                description="List of community documents.",
                schema=CommunityDocSerializer(many=True),
            ),
            400: "Error occurred while fetching documents.",
        },
    )
    def get(self, request, *args, **kwargs):
        try:
            community_id = request.GET.get('community_id')
            search_query = request.GET.get('search', '')
            access = request.GET.get('access', 'private').lower()
            user_id = request.GET.get('user_id')
            start_date_str = request.GET.get("start_date")
            end_date_str = request.GET.get("end_date")
            doc_type_name_display_filter = request.GET.get("doc_type_display")
            version_start_str = request.GET.get("version_start_date")
            version_end_str = request.GET.get("version_end_date")

            if not community_id:
                return utils.error_response(
                    message=constants.MESSAGES["COMMUNITY_ID_MISSING"],
                    errors="community_id is required",
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # Get the community instance
            try:
                community = CommunityInformation.objects.get(id=community_id)
            except CommunityInformation.DoesNotExist:
                return utils.success_response(
                    message=constants.MESSAGES["ERROR_COMMUNITY_NOT_FOUND"],
                    data={
                        "count": 0,
                        "has_next": False,
                        "has_previous": False,
                        "data": []
                    },
                    status_code=status.HTTP_200_OK,
                    api_status_code=status.HTTP_200_OK,
                )

            # Public Access: No user_id required, return only public documents
            if access == "public":
                # Fetch only public documents
                community_docs = CommunityDoc.objects.filter(
                    community_id=community_id,
                    doc_type__name="public"
                )

            # Private or All Access: Require user_id
            elif access in ["private", "all"]:
                if not user_id:
                    return utils.error_response(
                        message="User authentication required for private or all access.",
                        errors="user_id is required",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

                try:
                    user = Users.objects.get(id=user_id)
                    user_role = (
                        user.get_role if callable(user.get_role) else user.get_role
                    )
                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES["ERROR_USER_NOT_FOUND"],
                        errors=f"User with ID {user_id} does not exist.",
                        status_code=status.HTTP_404_NOT_FOUND,
                    )

                # Super Admin gets full access to all documents (both public and private)
                if user_role == "Super Admin":
                    if access == "all":
                        community_docs = CommunityDoc.objects.filter(
                            community_id=community_id
                        )
                    else:
                        community_docs = CommunityDoc.objects.filter(
                            community_id=community_id, doc_type__name=access
                        )

                else:
                    # Fetch owner of the community
                    owner = None
                    has_active_subscription = False

                    if community.owned_by:
                        try:
                            owner = Users.objects.get(id=community.owned_by)
                            has_active_subscription = owner.is_super_subscribed or (
                                owner.is_trial_activated
                                and owner.trial_started_at
                                and owner.trial_ends_at
                                and owner.trial_ends_at >= timezone.now()
                            )
                        except Users.DoesNotExist:
                            has_active_subscription = False

                    is_owner = str(community.owned_by) == str(user_id)
                    is_homeowner = user_role == "Homeowner"

                    # Private Access
                    if access == "private":
                        if is_owner or (is_homeowner and has_active_subscription):
                            community_docs = CommunityDoc.objects.filter(community_id=community_id, doc_type__name="private")
                        else:
                            return utils.success_response(
                                message="Unauthorized access to private documents.",
                                data={
                                    "count": 0,
                                    "has_next": False,
                                    "has_previous": False,
                                    "data": [],
                                },
                                status_code=status.HTTP_200_OK,
                                api_status_code=status.HTTP_200_OK,
                            )

                    # All Access
                    elif access == "all":
                        if is_owner:
                            community_docs = CommunityDoc.objects.filter(
                                community_id=community_id
                            )
                        else:
                            community_docs = CommunityDoc.objects.filter(
                                community_id=community_id, doc_type__name="public"
                            )

            else:
                return utils.error_response(
                    message=constants.MESSAGES["INVALID_ACCESS_TYPE"],
                    errors=None,
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # Apply search filter if provided
            if search_query:
                community_docs = community_docs.filter(
                    Q(document_name__icontains=search_query)
                )

            if start_date_str and end_date_str:
                try:
                    start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
                    end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()

                    if start_date_str > end_date_str:
                        return utils.error_response(
                            message="start_date must be before or equal to end_date.",
                            errors="Invalid date range",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        ) 
                    
                    community_docs = community_docs.filter(
                        created_date__date__range=(start_date, end_date)
                    )   
                
                except ValueError:
                        return utils.error_response(
                            message="Invalid date format. Use YYYY-MM-DD for start_date and end_date.",
                            errors="Invalid date format",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )
            # doc_type_name_display_filter = request.GET.get("doc_type_display")
            if doc_type_name_display_filter:
                community_docs = community_docs.filter(
                    doc_type__name__icontains=doc_type_name_display_filter
                )

            
            if version_start_str or version_end_str:
                try:
                    version_start = datetime.strptime(version_start_str, "%Y-%m-%d").date() if version_start_str else None
                    version_end = datetime.strptime(version_end_str, "%Y-%m-%d").date() if version_end_str else None

                    if version_start and version_end and version_start > version_end:
                        return utils.error_response(
                            message="version_start_date must be before or equal to version_end_date.",
                            errors="Invalid version date range",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )

                    if version_start and version_end:
                        community_docs = community_docs.filter(version_date__range=(version_start, version_end))
                    elif version_start:
                        community_docs = community_docs.filter(version_date__gte=version_start)
                    elif version_end:
                        community_docs = community_docs.filter(version_date__lte=version_end)

                except ValueError:
                    return utils.error_response(
                        message="Invalid version date format. Use YYYY-MM-DD.",
                        errors="Invalid version date format",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )    
                                

            sort_by = request.GET.get("sort_by","created_date")
            sort_order = request.GET.get("sort_order", "desc")

            allowed_sort_fields = ["document_name", "version_date", "modified_date"]

            if sort_by not in allowed_sort_fields:
                sort_by = "modified_date"

            ordering = f"-{sort_by}" if sort_order == "desc" else sort_by
            community_docs = community_docs.order_by(ordering)    

            # Apply pagination
            paginator = CustomPagination()
            paginated_queryset = paginator.paginate_queryset(community_docs, request)
            serializer = CommunityDocSerializer(paginated_queryset, many=True)

            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_FETCH_SUCCESS"],
                data={
                    "count": paginator.page.paginator.count,
                    "has_next": paginator.page.has_next(),
                    "has_previous": paginator.page.has_previous(),
                    "data": serializer.data,
                },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_FETCH_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    @swagger_auto_schema(
        operation_description="Upload a new document for a community.",
        request_body=openapi.Schema(
            type=openapi.TYPE_OBJECT,
            properties={
                'doc_type': openapi.Schema(type=openapi.TYPE_INTEGER, description='ID of the document type'),
                'user_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='ID of the uploading user'),
                'community_documents': openapi.Schema(type=openapi.TYPE_FILE, description='Document file(s)'),
                'community_id': openapi.Schema(type=openapi.TYPE_INTEGER, description='Community ID for private documents'),
            },
            required=['doc_type', 'user_id', 'community_documents'],
        ),
        responses={
            200: openapi.Response("Document uploaded successfully."),
            400: "Invalid input or error during document upload.",
        },
    )
    def post(self, request, *args, **kwargs):
        try:
            doc_type_id = request.data.get('doc_type')
            user_id = request.data.get('user_id')
            community_id = request.data.get('community_id')

            # Validate DocType
            try:
                doc_type = DocType.objects.get(id=doc_type_id)
            except DocType.DoesNotExist:
                return utils.error_response(
                    message=constants.MESSAGES["INVALID_DOC_TYPE"],
                    errors="DocType with the provided ID does not exist.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Validate User
            try:
                user_instance = Users.objects.get(id=user_id)
            except Users.DoesNotExist:
                return utils.error_response(
                    message=constants.MESSAGES["USER_NOT_FOUND"],
                    errors="User with the provided ID does not exist.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Validate Community
            try:
                community_instance = CommunityInformation.objects.get(id=community_id)
            except CommunityInformation.DoesNotExist:
                return utils.error_response(
                    message=constants.MESSAGES["ERROR_COMMUNITY_NOT_FOUND"],
                    errors="Community with the provided ID does not exist.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Get uploaded documents
            community_documents = request.FILES.getlist('community_documents')
            if not community_documents:
                return utils.error_response(
                    message=constants.MESSAGES["DOCUMENT_NOT_FOUND"],
                    errors="No community documents uploaded.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )
            if len(community_documents) > 5:
                return utils.error_response(
                    message="Upload limit exceeded",
                    errors="You can only upload a maximum of 5 documents at a time.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            document_payload = []


            for doc in community_documents:
                try:
                    file_name = doc.name

                    doc_instance = CommunityDoc.objects.create(
                    community_id=community_instance,
                    doc_type=doc_type,
                    community_documents=doc,
                    document_uploaded_by=user_instance,
                    document_name=doc.name,
                )

                    document_payload.append({
                        "id": str(doc_instance.id),
                        "name": file_name,
                    })

                except Exception as e:
                    continue  # skip this file if error

            if not document_payload:
                return utils.error_response(
                    message="No valid documents processed.",
                    errors="All document uploads failed.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_UPLOAD_STARTED"],
                data={
                    "community_id": str(community_instance.id),
                    "documents_count": len(document_payload),
                    "documents": document_payload,
                },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_CREATION_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    @swagger_auto_schema(
        operation_description="Delete a specific community document.",
        manual_parameters=[
            openapi.Parameter('document_id', openapi.IN_PATH, description="Document ID to delete", type=openapi.TYPE_INTEGER),
        ],
        responses={
            200: "Document deleted successfully.",
            404: "Document not found.",
        },
    )
    def delete(self, request, *args, **kwargs):
        try:
            document_id = kwargs.get('document_id')
            document_info = CommunityDoc.objects.get(id=document_id)
            vector_ids = document_info.vector_id

            if vector_ids:
                try:
                    import requests
                    response = requests.delete(
                        f"{settings.AI_SITE_URL}/delete_vectors",
                        data=json.dumps({"ids": vector_ids}),
                        headers=HEADERS,
                    )

                    response_json = response.json()
                    if response_json.get("response_code") == 200:
                        document_info.delete()
                    else:
                        return utils.error_response(
                            message="Failed to delete vector data from AI service.",
                            errors={"vector_deletion": response.text},
                            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        )

                except Exception as e:
                    return utils.error_response(
                        message="Exception occurred during vector deletion from AI service.",
                        errors={"exception": str(e)},
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    )
            else:
                    document_info.delete()

            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_DELETED_SUCCESS"],
                data=None,
                status_code=status.HTTP_200_OK,
            )

        except CommunityDoc.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )

    @swagger_auto_schema(
        operation_description="Update a specific document's details.",
        manual_parameters=[
            openapi.Parameter('document_id', openapi.IN_PATH, description="Document ID to update", type=openapi.TYPE_INTEGER),
        ],
        request_body=CommunityDocSerializer,
        responses={
            200: "Document updated successfully.",
            404: "Document not found.",
            400: "Invalid data provided.",
        },
    )
    def put(self, request, *args, **kwargs):
        try:
            community_id = request.data.get('community_id')
            user_id = request.data.get('user_id')
            documents = request.data.get('documents', [])

            if not documents or not isinstance(documents, list):
                return utils.error_response(
                    message="Invalid payload",
                    errors="Field 'documents' must be a non-empty list.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            updated_docs = []
            should_trigger_task = False

            for doc in documents:
                doc_id = doc.get('id')
                new_name = doc.get('name')
                version_date = doc.get('version_date')
                doc_type_id = doc.get('doc_type_id')

                if not doc_id:
                    continue

                try:
                    doc_obj = CommunityDoc.objects.get(id=doc_id)

                    if new_name:
                        doc_obj.document_name = new_name.strip()

                    if version_date:
                        new_version_date = datetime.strptime(version_date, "%d-%m-%Y").date()
                        doc_obj.version_date = new_version_date
                        should_trigger_task = True
                    elif not doc_obj.version_date:
                        should_trigger_task = True

                    if doc_type_id:
                        try:
                            doc_obj.doc_type = DocType.objects.get(id=doc_type_id)
                        except DocType.DoesNotExist:
                            continue  # Skip invalid doc_type_id

                    doc_obj.save()

                    updated_docs.append({
                        "id": str(doc_obj.id),
                        "name": doc_obj.document_name,
                        "version_date": doc_obj.version_date.strftime("%Y-%m-%d") if doc_obj.version_date else None
                    })

                except CommunityDoc.DoesNotExist:
                    continue

            task_id = None
            if should_trigger_task and CommunityInformation.objects.filter(id=community_id).last().approval_status not in ['pending', 'rejected']:
                # Trigger the Celery task asynchronously
                task_result = create_private_documents_task.delay(community_id, user_id)
                task_id = task_result.id  # Get the Celery task ID

            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_UPDATED_SUCCESS"],
                data={
                    "updated_documents": updated_docs,
                    "task_id": task_id
                },
                status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_UPDATE_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class DocTypeListAPIView(APIView):
    """
    API view to retrieve all document types.
    """
    permission_classes = [IsAuthenticated] 
    @swagger_auto_schema(
        operation_description="Retrieve the list of all document types.",
        responses={
            200: openapi.Response(
                description="List of document types.",
                schema=DocTypeSerializer(many=True),
            ),
            400: "Error occurred while fetching document types.",
        },
    )
    def get(self, request, *args, **kwargs):
        try:
            doc_types = DocType.objects.all()  # Fetch all DocType records
            serializer = DocTypeSerializer(doc_types, many=True)
            return utils.success_response(
                message=constants.MESSAGES["DOC_TYPES_FETCH_SUCCESS"],
                data=serializer.data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["DOC_TYPES_FETCH_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class GetDocumentById(APIView):
    """
    API view to retrieve a specific document by its ID.
    """
    permission_classes = [IsAuthenticated] 
    @swagger_auto_schema(
        operation_description="Retrieve a specific document by its ID.",
        manual_parameters=[
            openapi.Parameter('document_id', openapi.IN_PATH, description="Document ID to fetch", type=openapi.TYPE_INTEGER),
        ],
        responses={
            200: openapi.Response(
                description="Document details.",
                schema=CommunityDocSerializer,
            ),
            404: "Document not found.",
            400: "Error occurred while fetching the document.",
        },
    )
    def get(self, request, *args, **kwargs):
        document_id = kwargs.get('document_id')
        try:
            document = CommunityDoc.objects.get(id=document_id)
            serializer = CommunityDocSerializer(document)
            return utils.success_response(
                message=constants.MESSAGES["DOCUMENT_FETCH_SUCCESS"],
                data=serializer.data,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )
        except CommunityDoc.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["DOCUMENT_FETCH_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
class RulesUpdationSyncApi(APIView):
    permission_classes = [IsAuthenticated]

    def reprocess_rules_for_all_docs(self, community_instance, starting_version_date):
        """
        Trigger rule generation sequentially for documents >= starting_version_date.
        """
        if isinstance(starting_version_date, str):
            try:
                starting_version_date = datetime.strptime(starting_version_date, "%d-%m-%Y")
            except ValueError:
                logger.error(f"Invalid date format passed to reprocess_rules_for_all_docs: {starting_version_date}")
                return None

        all_docs = CommunityDoc.objects.filter(
            community_id=community_instance,
            version_date__isnull=False,
            version_date__gte=starting_version_date
        ).order_by("version_date")

        if not all_docs.exists():
            logger.warning(f"No eligible documents to reprocess for community {community_instance.id} starting from {starting_version_date}")
            return None

        full_chain = None

        for doc in all_docs:
            version_date_str = doc.version_date.strftime("%Y-%m-%d") if doc.version_date else None

            rules_payload = {
                "community_id": str(community_instance.id),
                "community_name": community_instance.community_name,
                "vector_id": str(community_instance.community_vector_ids) if community_instance.community_vector_ids else None,
                "old_doc_rules": community_instance.community_rule or "None",
                "latest_version_date": version_date_str,
            }

            doc_chain = chain(
                call_external_api.s({
                        "url": f"{settings.AI_SITE_URL}/community_rules_from_doc_new",
                    "payload": rules_payload
                }),
            )

            full_chain = doc_chain if full_chain is None else chain(full_chain, doc_chain)

        task = full_chain.apply_async()
        logger.info(f"Triggered partial rule reprocessing for community {community_instance.id} from {starting_version_date}, Task ID: {task.id}")
        return task


    def update_version_date_in_ai(self, doc_obj, new_version_date):
        try:
            response = requests.put(
                f"{settings.AI_SITE_URL}/update_version_date",
                data=json.dumps({
                    "ids": doc_obj.vector_id,
                    "version_date": new_version_date.strftime("%Y-%m-%d")
                }),
                headers=HEADERS
            )
            response_json = response.json()
            if response_json.get("response_code") == 200:
                logger.info(f"Version_date updated in AI for doc_id {doc_obj.id}")
            else:
                logger.error(f"Failed AI update for version_date: {response.text}")
        except Exception as e:
            logger.error(f"Exception during version_date update for doc_id {doc_obj.id}: {e}")

    def put(self, request, *args, **kwargs):
        try:
            community_id = request.data.get("community_id")
            document_id = request.data.get("id")
            file_name = request.data.get("name")
            new_version_date_str = request.data.get("version_date")

            if not community_id:
                return utils.error_response(
                    message="Community ID is required.",
                    errors="Missing community_id in request.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                community_instance = CommunityInformation.objects.get(id=community_id)
            except CommunityInformation.DoesNotExist:
                return utils.error_response(
                    message=constants.MESSAGES["ERROR_COMMUNITY_NOT_FOUND"],
                    errors="Community with the provided ID does not exist.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            if document_id:
                try:
                    doc_obj = CommunityDoc.objects.get(id=document_id)
                except CommunityDoc.DoesNotExist:
                    return utils.error_response(
                        message="Document not found.",
                        errors="Invalid doc_id.",
                        status_code=status.HTTP_404_NOT_FOUND,
                    )

                updated = False
                update_msgs = []
                trigger_rules_sync = False

                if file_name and file_name != doc_obj.document_name:
                    doc_obj.document_name = file_name
                    updated = True
                    update_msgs.append("file_name")

                if new_version_date_str:
                    try:
                        new_version_date = datetime.strptime(new_version_date_str, "%d-%m-%Y")
                    except ValueError:
                        return utils.error_response(
                            message="Invalid version_date format. Use DD-MM-YYYY.",
                            errors="Invalid date format.",
                            status_code=status.HTTP_400_BAD_REQUEST,
                        )

                    if new_version_date != doc_obj.version_date:
                        doc_obj.version_date = new_version_date
                        updated = True
                        update_msgs.append("version_date")
                        trigger_rules_sync = True

                        if new_version_date and doc_obj.vector_id:
                            self.update_version_date_in_ai(doc_obj, new_version_date)

                if updated:
                    doc_obj.save()

                    task = None
                    if trigger_rules_sync:
                        task = self.reprocess_rules_for_all_docs(community_instance, new_version_date)

                    if "file_name" in update_msgs and "version_date" in update_msgs:
                        message = "File name and version date updated successfully"
                    elif "file_name" in update_msgs:
                        message = "File name updated successfully"
                    else:
                        message = "Version date updated successfully"

                    response_data = {
                        "doc_id": doc_obj.id
                    }

                    if task:
                        response_data["task_id"] = task.id
                        response_data["document"] = {
                            "id": doc_obj.id,
                            "version_date": doc_obj.version_date,
                            "is_rules_verified": doc_obj.is_rules_verified,
                        }

                    return utils.success_response(
                        message=constants.MESSAGES["RULES_SYNC_SUCCESS"] if task else message,
                        data=response_data,
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK
                    )

            # No doc_id provided: trigger full rule processing
            if not CommunityDoc.objects.filter(community_id=community_instance).exists():
                return utils.error_response(
                    message=constants.MESSAGES["NO_DOCS_FOUND"],
                    errors="No documents to process.",
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            task = self.reprocess_rules_for_all_docs(community_instance, new_version_date_str)

            return utils.success_response(
                message=constants.MESSAGES["RULES_SYNC_SUCCESS"],
                data={"task_id": task.id if task else None},
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )

        except Exception as e:
            logger.exception("Exception in RulesUpdationSyncApi:")
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
