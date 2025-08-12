# Create your views here.
import math
from django.utils import timezone
from HOA_Verified import utils
from authentication.models import Users, ClaimCommunityRequest, ClaimUploadedDocuments
from rest_framework import status
from rest_framework.views import APIView
from rest_framework import generics
from celery import chain
from rest_framework.response import Response

from community.serializers import ClaimCommunityRequestDocumentSerializer, CommunityInformationSerializer,\
    BoardMemberAddedSerializer, BoardMemberSerializer, BoardRequirementsSerializer
from ..models import CommunityInformation, CommunityVisitorDocument, CommunityVisitorFactCheck,VisitorTrack,\
    BoardMember, BoardRequirements
from datetime import datetime, timedelta
from HOA_Verified import utils, constants, settings
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q
from rest_framework.pagination import PageNumberPagination
from authentication.permissions import IsAssociationManager

from rest_framework.exceptions import NotFound
from HOA_Verified.utils import create_private_documents_task


class CustomPagination(PageNumberPagination):
    page_size = 10  # Default page size
    page_size_query_param = 'page_size'
    max_page_size = 100


class ClaimCommunityRequestCreateAPIView(APIView):
    """
    API View for creating, updating, and fetching claim requests for communities.
    """
    permission_classes = [IsAuthenticated] 
    def post(self, request, *args, **kwargs):
        """
        Handles the creation of a claim request for a community.
        """
        try:
            claim_by_current_user_id = request.POST.get('claim_by_current_user_id')
            claim_for_community_id = request.POST.get('claim_for_community_id')
            key_status = request.POST.get("status")
            description = request.POST.get('description')
            doc_files = request.FILES.getlist('doc_file')

            user = Users.objects.get(id=claim_by_current_user_id)
            community = CommunityInformation.objects.get(id=claim_for_community_id)


            claim_community_request = ClaimCommunityRequest.objects.create(
                claim_by_current_user_id=user,
                claim_for_community_id=community,
                description=description,
                status=key_status
            )

            community.claim_status = '2'
            community.save()

            documents_data = [
                {
                    "id": ClaimUploadedDocuments.objects.create(
                        claim_community_id=claim_community_request,
                        doc_file=item
                    ).id,
                    "doc_file": item.url,
                }
                for item in doc_files
            ]

            return utils.success_response(
                message=constants.MESSAGES["SUCCESS_CREATE"],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Users.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_USER_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )

        except CommunityInformation.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_COMMUNITY_NOT_FOUND'],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    def put(self, request, *args, **kwargs):
        """
        Handles updating the status of a claim request.
        """
        try:
            data = request.data
            claim_community_request_id = data.get("claim_id")
            community_request_id = data.get("community_id")
            key_status = data.get("status")

            community = CommunityInformation.objects.get(id=community_request_id)
            
            claim_community_request_obj = ClaimCommunityRequest.objects.get(
                id=claim_community_request_id
            )

            claim_community_request_obj.status = key_status
            claim_community_request_obj.approved_date = datetime.now()
            claim_community_request_obj.save()
            
            if key_status == 'accept':
                community.claim_status = '1'
                community.save()
                
                user_id = claim_community_request_obj.claim_by_current_user_id.id
                try:
                    user = Users.objects.get(id=user_id)
                except Users.DoesNotExist:
                    return utils.error_response(
                        message=constants.MESSAGES['ERROR_USER_NOT_FOUND'],
                        errors="User with ID {} not found".format(user_id),
                        status_code=status.HTTP_404_NOT_FOUND,
                    )

                owned_communities_count = ClaimCommunityRequest.objects.filter(
                    claim_by_current_user_id=user.id,
                    claim_for_community_id__soft_delete=False,
                    status='accept'
                ).exclude(claim_for_community_id__approval_status='pending').count()
                
                if owned_communities_count == 1 and not user.is_trial_activated:
                    user.is_trial_activated = True
                    user.trial_started_at = timezone.now()
                    user.trial_ends_at = timezone.now() + timedelta(days=30)
                    user.trial_community = community
                    user.save()
            
            if key_status == 'decline':
                community.claim_status = '3'
                community.save()
                
            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_STATUS_UPDATE'],
                data=None,
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except ClaimCommunityRequest.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_CLAIM_NOT_FOUND'],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

    def get(self, request, *args, **kwargs):
        """
        Fetches all claim requests.
        """
        try:
            search_query = request.GET.get('search', '')  # Get search parameter
            claim_community_requests = ClaimCommunityRequest.objects.filter(status='pending')
            
            if search_query:
             claim_community_requests = claim_community_requests.filter(
             Q(claim_for_community_id__community_name__icontains=search_query)
             )
                
            paginator = CustomPagination()
            paginated_communities = paginator.paginate_queryset(claim_community_requests, request)
            serializer = ClaimCommunityRequestDocumentSerializer(paginated_communities, many=True)
            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_FETCH'],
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
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
            
    def delete(self, request, *args, **kwargs):
        try:
            community_id = kwargs.get('id')
            claim_community_info = ClaimCommunityRequest.objects.get(id=community_id)

            community = claim_community_info.claim_for_community_id
            community.owned_by = None
            community.claim_status = '0'
            community.save()

            claim_community_info.delete()

            return utils.success_response(
                message=constants.MESSAGES["CLAIM_COMMUNITY_DELETE_SUCCESS"],
                data=None,
                status_code=status.HTTP_204_NO_CONTENT,
                api_status_code=status.HTTP_204_NO_CONTENT
            )
        except ClaimCommunityRequest.DoesNotExist:
            return utils.error_response(
                message=constants.MESSAGES["COMMUNITY_NOT_FOUND"],
                errors=None,
                status_code=status.HTTP_404_NOT_FOUND,
            )
        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["COMMUNITY_DELETE_ERROR"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class ClaimCommunityRequestbyStatus(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        try:
            search_query = request.GET.get("search", "").strip()

            # Fetch Approval requests first
            pending_communities = CommunityInformation.objects.filter(
                owned_by=id, approval_status='pending'
            )
            approval_requests = ClaimCommunityRequest.objects.filter(
                claim_for_community_id__in=pending_communities
            )

            # Fetch Claims requests second
            claim_requests = ClaimCommunityRequest.objects.filter(
                claim_by_current_user_id=id, status='pending'
            )

            # Fetch Communities requests last
            community_requests = ClaimCommunityRequest.objects.filter(
                claim_by_current_user_id=id,
                claim_for_community_id__soft_delete=False,
                status='accept'
            ).exclude(claim_for_community_id__approval_status='pending')

            # If search query exists, filter all querysets by community name or other fields
            if search_query:
                approval_requests = approval_requests.filter(
                    Q(claim_for_community_id__community_name__icontains=search_query)
                )
                claim_requests = claim_requests.filter(
                    Q(claim_for_community_id__community_name__icontains=search_query)
                )
                community_requests = community_requests.filter(
                    Q(claim_for_community_id__community_name__icontains=search_query)
                )

            # Combine all filtered results
            combined_requests = list(approval_requests) + list(claim_requests) + list(community_requests)

            # Apply pagination to the combined list
            paginator = CustomPagination()
            paginated_requests = paginator.paginate_queryset(combined_requests, request)

            # Serialize the paginated data
            serializer = ClaimCommunityRequestDocumentSerializer(paginated_requests, many=True)

            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_FETCH'],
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
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class GetCommunityByUserID(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, id):
        try:
            # Fetch Approval requests first
            approved_communities = CommunityInformation.objects.filter(
                owned_by=id, approval_status='approved'
            )

            # Fetch Communities requests last
            community_requests = ClaimCommunityRequest.objects.filter(
                claim_by_current_user_id=id,
                claim_for_community_id__in= approved_communities,
                claim_for_community_id__soft_delete=False,
                status='accept',
                is_subscribed=False,
            )

            # Combine querysets in desired order: Approval -> Claims -> Communities
            combined_requests = list(community_requests)

            # Apply pagination to the combined list
            paginator = CustomPagination()
            paginated_requests = paginator.paginate_queryset(combined_requests, request)

            # Serialize the paginated data
            serializer = ClaimCommunityRequestDocumentSerializer(paginated_requests, many=True)

            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_FETCH'],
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
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class GetAllCommunityWithClaimStatus(APIView):
    """
    API view to retrieve a paginated list of communities with claim status,
    optionally filtered by a search query. Only accessible to authenticated users.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        try:
            search_query = request.GET.get("search", "")
            communities = CommunityInformation.objects.filter(soft_delete=False)
            if search_query:
                communities = communities.filter(
                    Q(community_name__icontains=search_query)
                )
            communities = communities.select_related("location").order_by(
                "created_date"
            )

            paginator = CustomPagination()
            try:
                paginated_communities = paginator.paginate_queryset(
                    communities, request
                )
            except NotFound:
                total_count = communities.count()
                total_pages = math.ceil(total_count / paginator.page_size) or 1
                request.GET._mutable = True
                request.GET["page"] = str(total_pages)
                paginated_communities = paginator.paginate_queryset(
                    communities, request
                )
                if not paginated_communities:
                    return utils.success_response(
                        message=constants.MESSAGES["COMMUNITY_FETCH_SUCCESS"],
                        data={
                            "count": total_count,
                            "has_next": False,
                            "has_previous": False,
                            "data": [],
                        },
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )

            serializer = CommunityInformationSerializer(
                paginated_communities, many=True
            )
            page = paginator.page
            return utils.success_response(
                message=constants.MESSAGES["COMMUNITY_FETCH_SUCCESS"],
                data={
                    "count": page.paginator.count,
                    "has_next": page.has_next(),
                    "has_previous": page.has_previous(),
                    "data": serializer.data,
                },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class PendingApprovalCommunitiesAPIView(APIView):
  
    permission_classes = [IsAuthenticated]

    def get(self, request, *args, **kwargs):
        """
        Handles GET requests for retrieving pending approval communities.

        Returns:
            Response: A list of community records with approval status as 'pending' or NULL,
            excluding soft-deleted entries.

        Raises:
            Exception: If any unexpected error occurs during data retrieval.
        """
        try:
            search_query = request.GET.get('search', '')  # Get search parameter
            communities = CommunityInformation.objects.filter(
                Q(approval_status='pending'),
                soft_delete=False
            ).prefetch_related('location')
            
            if search_query:
                communities = communities.filter(
                   Q(community_name__icontains=search_query)
                )
            paginator = CustomPagination()
            paginated_communities = paginator.paginate_queryset(communities, request)
            serializer = CommunityInformationSerializer(paginated_communities, many=True)

            return utils.success_response(
                message=constants.MESSAGES["COMMUNITY_FETCH_SUCCESS"],
                 data={
                    "count": paginator.page.paginator.count,
                    "has_next": paginator.page.has_next(),
                    "has_previous": paginator.page.has_previous(),
                    "data": serializer.data
                 },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
    
    def put(self, request):
        """
        Updates the approval status of a community.

        Args:
            request (HttpRequest): The request object containing community_id and approval_status.

        Returns:
            Response: A success or error response based on the update operation.
        """
        
        try:
            community_id = request.data.get('community_id')
            approval_status = request.data.get('approval_status')

            if not community_id or not approval_status:
                return utils.error_response(
                    message=constants.MESSAGES["INVALID_INPUT_DATA"],
                    errors="Both community_id and approval_status are required.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            # Check if approval_status is valid
            valid_statuses = ['approved', 'rejected']
            if approval_status not in valid_statuses:
                return utils.error_response(
                    message=constants.MESSAGES["INVALID_APPROVAL_STATUS"],
                    errors=f"Invalid status: {approval_status}. Must be 'approved' or 'rejected'.",
                    status_code=status.HTTP_400_BAD_REQUEST,
                )

            try:
                community = CommunityInformation.objects.get(id=community_id)
            except CommunityInformation.DoesNotExist:
                return utils.error_response(
                    message=constants.MESSAGES["COMMUNITY_NOT_FOUND"],
                    errors=None,
                    status_code=status.HTTP_404_NOT_FOUND,
                )

            community.approval_status = approval_status
            community.save()
            
            if approval_status == 'approved':
                # Find the user who claimed this community
                claim = ClaimCommunityRequest.objects.filter(
                    claim_for_community_id=community_id,
                    status='accept'
                ).first()

                if claim:
                    user = claim.claim_by_current_user_id

                    # Check if this is the only approved community for the user
                    owned_communities_count = ClaimCommunityRequest.objects.filter(
                        claim_by_current_user_id=user.id,
                        claim_for_community_id__soft_delete=False,
                        status='accept'
                    ).count()

                    if owned_communities_count == 1 and not user.is_trial_activated:
                        user.is_trial_activated = True
                        user.trial_started_at = timezone.now()
                        user.trial_ends_at = timezone.now() + timedelta(days=30)
                        user.trial_community = community
                        user.save()
                        
                task_result = create_private_documents_task.delay(community_id, user.id)
                task_id = task_result.id

            return utils.success_response(
                message=constants.MESSAGES["COMMUNITY_UPDATE_SUCCESS"],
                data={"community_id": community.id, "approval_status": community.approval_status, "task_id": task_id},
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES["ERROR_GENERAL"],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class AllCountView(APIView):
     def get(self,request):
        try:
            claim_community_requests = ClaimCommunityRequest.objects.filter(status='pending')
            communities = CommunityInformation.objects.filter(
                Q(approval_status='pending'),
                soft_delete=False
            )
            visitor_documents = CommunityVisitorDocument.objects.filter(approval_status='pending')
            fact_check_obj = CommunityVisitorFactCheck.objects.filter(approval_status='pending')
            return utils.success_response(
                message=constants.MESSAGES['SUCCESS_FETCH'],
                data={
                    'claim_count':claim_community_requests.count(),
                    'communities_Approval_count':communities.count(),
                    'visitor_documents_count':visitor_documents.count(),
                    'fact_check_obj':fact_check_obj.count()
                    },
                status_code=status.HTTP_200_OK,
                api_status_code=status.HTTP_200_OK,
            )

        except Exception as e:
            return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class DashboardCountView(APIView):
    def get(self, request):
            try:
                total_communities = CommunityInformation.objects.filter(soft_delete=False)
                total_associate_managers = Users.objects.filter(role_id__role_name="Association Manager")
                total_home_owner = Users.objects.filter(role_id__role_name="Homeowner")
                total_vendor = Users.objects.filter(role_id__role_name="Vendor")
                total_visitors = VisitorTrack.objects.all()
               
                return utils.success_response(
                        message=constants.MESSAGES['SUCCESS_FETCH'],
                        data={
                             'total_communities':total_communities.count(),
                             'total_associate_managers':total_associate_managers.count(),
                             'total_home_owner':total_home_owner.count(),
                             'total_Vendor':total_vendor.count(),
                             'total_visitors':total_visitors.count()
                            },
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )
            except Exception as e:
                return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )

class DashboardCountAssociateManagerView(APIView):
    def get(self,request,id):
            try:
                 total_community_associate = ClaimCommunityRequest.objects.filter(claim_by_current_user_id=id).filter(status='accept').all()
                 return utils.success_response(
                        message=constants.MESSAGES['SUCCESS_FETCH'],
                        data={
                            'total_community_associate':total_community_associate.count()
                            },
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )
            except Exception as e:
                return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=str(e),
                status_code=status.HTTP_400_BAD_REQUEST,
            )
       
class BoardMemberAddedAPIView(APIView):
    """Verify if board member added"""
    permission_classes = [IsAuthenticated, IsAssociationManager]
    
    def post(self, request):
        serializer =  BoardMemberAddedSerializer(data=request.data)
        if serializer.is_valid():
            email =  serializer.validated_data['email']
            community_id = serializer.validated_data['community_id']
            
            user = Users.objects.filter(email=email).first()
            dct = {}
            if user:
                is_board_member = BoardMember.objects.filter(user=user.id).exists()
                if is_board_member:
                    dct["is_board_member"] = is_board_member
                else:
                    dct["first_name"] = user.first_name
                    dct["last_name"] = user.last_name
                    dct["address"] = user.address
                    dct["telephone"] = user.phone_number
                    dct["is_board_member"] = is_board_member
            else:
                dct["is_board_member"] = False
                dct["new_user"] = True
                
            return utils.success_response(
                        message=constants.MESSAGES['SUCCESS_FETCH'],
                        data=dct,
                        status_code=status.HTTP_200_OK,
                        api_status_code=status.HTTP_200_OK,
                    )
        return utils.error_response(
                message=constants.MESSAGES['ERROR_GENERAL'],
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class CreateBoardMemberAPIView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    queryset = BoardMember.objects.all()
    serializer_class = BoardMemberSerializer

class RetrieveUpdateDestroyBoardMemberAPIView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    queryset = BoardMember.objects.all()
    serializer_class = BoardMemberSerializer

class ListBoardMembersAPIView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    serializer_class = BoardMemberSerializer
    
    def get_queryset(self):
        community_id = self.kwargs.get('community_id')
        if community_id:
            return BoardMember.objects.filter(community_id=community_id).select_related('user')
        return BoardMember.objects.none()

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        count = queryset.count()
        valid_count = queryset.filter(certificate__isnull=False).exclude(certificate='').filter(continuing_education__gte=timezone.now().date()).count()
        is_compliant = valid_count == count if count>=3 else False
        
        response_data = {
            'is_compliant': is_compliant,
            'results': serializer.data
        }
        return Response(response_data, status=status.HTTP_200_OK, )


class BoardRequirementsDetailsAPIView(APIView):
    """Board Requirements Details"""
    permission_classes = [IsAuthenticated, IsAssociationManager]
    
    def get(self, request):
        try:
            type = request.query_params.get('type')
            queryset = BoardRequirements.objects.filter(type=type)
            serializer = BoardRequirementsSerializer(queryset, many=True).data
            return utils.success_response(
                            message=constants.MESSAGES['SUCCESS_FETCH'],
                            data=serializer,
                            status_code=status.HTTP_200_OK,
                            api_status_code=status.HTTP_200_OK,
                        )
        except Exception as e:
            return utils.error_response(
                    message=constants.MESSAGES['ERROR_GENERAL'],
                    errors=str(e),
                    status_code=status.HTTP_400_BAD_REQUEST,
                )