from django.urls import path

from community.views.associationmanageview import AllCountView, ClaimCommunityRequestCreateAPIView, ClaimCommunityRequestbyStatus, DashboardCountAssociateManagerView, DashboardCountView, GetAllCommunityWithClaimStatus, GetCommunityByUserID, PendingApprovalCommunitiesAPIView,\
    BoardMemberAddedAPIView, ListBoardMembersAPIView, CreateBoardMemberAPIView, RetrieveUpdateDestroyBoardMemberAPIView, BoardRequirementsDetailsAPIView
from community.views.communitycomplianceview import ComplianceCategoryApi, ComplianceCategoryAPIView, ComplianceCategoryDetailsAPIView, ComplianceCommentsAPIView
from community.views.communitydirectoryview import CommunityGroupCreateView, UpdateCommunityGroupDirectoryView
from community.views.communitydocview import CommunityDocCreationAPIView, DocTypeListAPIView, GetDocumentById,RulesUpdationSyncApi
from community.views.communityview import ClaimCommunityView, CommunityCheckOrCreateView, CommunityDocNameListView, CommunityInfoAPIView, CommunityInfobyCityAndCommunityName, CommunityInfobyId, CommunitySearchView, GetAllCommunity, GetCommunityByPagination, PropertyView
from community.views.contactusview import ContactUsView
from community.views.homeownerview import AddMultipleHomeOwners, AssignUserToCommunityView, CommunityHomeOwnersView, HomeOwnersView, UnsignUserToCommunityView, UserCommunitiesView
from community.views.superadminview import AITrainingView, CommunityVisitorDocumentViewSuperAdmin, CommunityVisitorFactCheckViewSuperAdmin, FloridaChaptersAPIView, BoardRequirementsListCreateAPIView, BoardRequirementsRetrieveUpdateAPIView
from community.views.vendorview import AllSubVendorType, GetAllCitiesList, RealtorProfileView, UpdateAdvertisementBanner, UploadAdvertisementBanner, VendorCheckOrCreateView, VendorDetailsViews,HealthAndCommunityExpertView
from community.views.visitorview import CommunityVisitorDocumentView, CommunityVisitorFactCheckAdminView
from community.views.ratingview import ScoringModelCreateView, ScoringModelRetrieveView, ScoringModelListView, CategoriesRatingAPIView, ScoringModelDeleteView, ApplyScoringModelAPIView,\
    CategoriesPercentageAPIView
from .views.celerystatus import TaskStatusView


urlpatterns = [
    path('', CommunityInfoAPIView.as_view(), name='community_info'),
    path('all-commuity-pagination', GetCommunityByPagination.as_view(), name='all-commuity-pagination'),
    path('all-community', GetAllCommunity.as_view(), name='get_all_community'),
    path('all-community-Claim-Status', GetAllCommunityWithClaimStatus.as_view(), name='get_all_community_with_Status'),
    path('pending-approval-communities', PendingApprovalCommunitiesAPIView.as_view(), name='pending_approval_communities'),
    path('documents/', CommunityDocCreationAPIView.as_view(), name='documents_get_create'),
    path('documents/<uuid:document_id>', CommunityDocCreationAPIView.as_view(), name='documents_delete_update'),
    path('documents/<uuid:document_id>/', GetDocumentById.as_view(), name='documents_delete_update'),
    path('<uuid:community_id>', CommunityInfoAPIView.as_view(), name='document_get_by_id'),
    path('<uuid:community_id>/', CommunityInfobyId.as_view(), name='community-detail_By_ID'),
    
    path('search/', CommunityInfobyCityAndCommunityName.as_view(), name='community_info'),
    path('community_doc_name_list/', CommunityDocNameListView.as_view(), name='community_doc_name_list'),
    path('community_doc_Type/', DocTypeListAPIView.as_view(), name='community_doc_type'),
    path('community_check_or_create/', CommunityCheckOrCreateView.as_view(), name='community_check_or_create'),
    path('vendor_check_or_create/', VendorCheckOrCreateView.as_view(), name='vendor_check_or_create'),
    
    
    path('claim/', ClaimCommunityRequestCreateAPIView.as_view(), name='claim_community_request_create'),
    path('claim/<int:id>', ClaimCommunityRequestCreateAPIView.as_view(), name='claim_community_request_delete'),
    path('assign-user/', AssignUserToCommunityView.as_view(), name='assign_user'), #need to send email while assigning user into a coomunity
    path('assign-user/<uuid:community_id>', AssignUserToCommunityView.as_view(), name='assign_user'), 
    path('unassign-user/<int:id>', UnsignUserToCommunityView.as_view(), name='unasign_user_to_community'), 
    path('unassign-user/', UnsignUserToCommunityView.as_view(), name='unasign_user_to_community'),
    path('home-owner/', HomeOwnersView.as_view(), name='home_owner'),
    path('<int:id>/communities/', UserCommunitiesView.as_view(), name='usercommunities'),
    path('community_claim_status/<int:id>', ClaimCommunityRequestbyStatus.as_view(), name='community_claim_status'),
    path('communities_by_user/<int:id>', GetCommunityByUserID.as_view(), name='communities_by_user'),
    
    path('add-multiple-home-owners/', AddMultipleHomeOwners.as_view(), name='add_multiple_home_owners'),
    
    path('visitor-document', CommunityVisitorDocumentView.as_view(), name='visitor_document'),
    path('visitor-fact-check', CommunityVisitorFactCheckAdminView.as_view(), name='visitor_fact_check'),
    
    path('visitor-document-admin/<uuid:community_id>', CommunityVisitorDocumentViewSuperAdmin.as_view(), name='visitor_document_admin'),
    path('visitor-document-admin', CommunityVisitorDocumentViewSuperAdmin.as_view(), name='visitor_document_admin'),
    path('visitor-fact-check-admin/<uuid:community_id>', CommunityVisitorFactCheckViewSuperAdmin.as_view(), name='visitor_fact_check_admin'),
    path('visitor-fact-check-admin', CommunityVisitorFactCheckViewSuperAdmin.as_view(), name='visitor_fact_check_admin'),
    path('all-count', AllCountView.as_view(), name='all_count'),
    path('dashboard-count', DashboardCountView.as_view(), name='dashboard_count'),
    path('dashboard-count-associate-manager/<int:id>', DashboardCountAssociateManagerView.as_view(), name='dashboard-count-associate-manager'),
    path('ai-training', AITrainingView.as_view(), name='ai_training'),
    path('ai-training/<int:id>', AITrainingView.as_view(), name='ai_training'),
    path('visitor-count', DashboardCountView.as_view(), name='visitor_count'),
    path('claimed-community/<int:id>', ClaimCommunityView.as_view(), name='claimed_community'),
    path('task-status/<str:task_id>/', TaskStatusView.as_view(), name='task_status'),
    path('community-homeowners/<str:community_id>', CommunityHomeOwnersView.as_view(), name='community_homeowners'),
    path('community-search/', CommunitySearchView.as_view(), name='community_search'),
    
    path('property', PropertyView.as_view(), name='property'),
    path('realtor',VendorDetailsViews.as_view(), name='realtor_service_provider'),
    path('vendor_details',VendorDetailsViews.as_view(), name='service_provider'),
    path('realtor-details',RealtorProfileView.as_view(),name='realtor_details'),
    path('get-all-subvendors',AllSubVendorType.as_view(),name='get-all-subvendors'),
    path('get-cities',GetAllCitiesList.as_view(),name="get-cities-with-zip-code"),

    path('upload-ads-banner',UploadAdvertisementBanner.as_view(),name="upload-ads-banner"),
    path('contact-us',ContactUsView.as_view(),name="contact-us"),
    path('create-group-directory',CommunityGroupCreateView.as_view(),name="create_group_directory"),
    path('update-group-directory/<int:group_id>',UpdateCommunityGroupDirectoryView.as_view(),name="update_group_directory"),
    path('update-realtor-ad-banner/',UpdateAdvertisementBanner.as_view(),name="update-realtor-ad-banner"),

    path('documents-in-sync',RulesUpdationSyncApi.as_view(), name='documents_in_sync'),
    path('health-and-community-expert',HealthAndCommunityExpertView.as_view(), name='health_and_community_expert'),

    
    path('compliance-category',ComplianceCategoryApi.as_view(), name='compliance_category'),
    path('compliance_category/<uuid:community_id>',ComplianceCategoryAPIView.as_view(), name='compliance_category'),
    path('compliance_category_details/<uuid:community_id>',ComplianceCategoryDetailsAPIView.as_view(), name='compliance_category'),
    path('all_florida_chapters', FloridaChaptersAPIView.as_view(), name='all_florida_chapters'),
    path('compliance-comments/', ComplianceCommentsAPIView.as_view(), name='compliance-comments'),
    path('compliance-comments/<int:comment_id>', ComplianceCommentsAPIView.as_view(), name='compliance-comments-delete'),
    
    #rating 
    path('scoring-models', ScoringModelCreateView.as_view(), name='scoring-model-create'),
    path('scoring-models-list/<uuid:community_id>', ScoringModelListView.as_view(), name='scoring-model-list'),
    path('scoring-models/<uuid:pk>/', ScoringModelRetrieveView.as_view(), name='scoring-model-retrieve'),
    path('scoring-models/<uuid:pk>/delete', ScoringModelDeleteView.as_view(), name='scoringmodel-delete'),
    path('category-rating/<uuid:community_id>/', CategoriesRatingAPIView.as_view(), name='scoring-model-rating'),
    path('apply-scoring-model', ApplyScoringModelAPIView.as_view(), name='apply-scoring-model'),
    path('category-percentage/<uuid:community_id>/', CategoriesPercentageAPIView.as_view(), name='apply-scoring-model'),

    #board member
    path('board-member-exist', BoardMemberAddedAPIView.as_view(), name='board_menber'),
    path('create-board-member', CreateBoardMemberAPIView.as_view(), name='create_board_member'),
    path('board-members-list/<uuid:community_id>', ListBoardMembersAPIView.as_view(), name='list_board_member'),
    path('board-requirements/', BoardRequirementsListCreateAPIView.as_view(), name='board-requirements-list-create'),
    path('update-board-member/<uuid:pk>', RetrieveUpdateDestroyBoardMemberAPIView.as_view(), name='retrieve-update-board-member'),
    path('board-requirements/<uuid:id>/', BoardRequirementsRetrieveUpdateAPIView.as_view(), name='boardrequirements-detail'),
    path('board-requirements-details', BoardRequirementsDetailsAPIView.as_view(), name='boardrequirements-detail'),
] 
