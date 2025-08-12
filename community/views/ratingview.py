import logging
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from rest_framework import generics, filters
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from ..models import ScoringModel, ComplianceCategory, CategoryWeightage, CategoriesRating, CategoryName,\
    CommunityInformation, BoardMember
from ..serializers import ScoringModelSerializer, ScoringModelListSerializer, CategoriesRatingSerialzer,\
    ApplyModelSerialzer, CategoriesPercentageSerializer
from authentication.permissions import IsAssociationManager
from HOA_Verified import utils, constants

logger = logging.getLogger(__name__)

class ScoringModelCreateView(generics.CreateAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    queryset = ScoringModel.objects.all()
    serializer_class = ScoringModelSerializer

class ScoringModelRetrieveView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    queryset = ScoringModel.objects.all()
    serializer_class = ScoringModelSerializer

class ScoringModelListView(generics.ListAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    serializer_class = ScoringModelListSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['title']

    def get_queryset(self):
        community_id = self.kwargs.get('community_id')
        if community_id:
            return ScoringModel.objects.filter(community=community_id)
        return ScoringModel.objects.none()

class ScoringModelDeleteView(generics.DestroyAPIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]
    queryset = ScoringModel.objects.all()
    serializer_class = ScoringModelSerializer
    
    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        logger.info(f"Calling ScoringModelDeleteView for deleting Scoring Model{instance.id}")
        self.perform_destroy(instance)
        return Response(
            {"message": "Scoring model and its related entries have been deleted."},
            status=status.HTTP_200_OK
        )
    
def categories_detail(community_id, scoring_model):
    logger.info(f"Calculating categories percentage for community {community_id}, scoring_model {scoring_model}")

    categories_per_details = []
    compliance_category = ComplianceCategory.objects.filter(community=community_id)
    category_weightage = CategoryWeightage.objects.filter(scoring_model__community=community_id, scoring_model=scoring_model).aggregate(total=Sum('weightage'))['total']
    for category in compliance_category:
        logger.info(f"Calculating categories percentage for category {category.category_name.id}, compliance category {category.id}")
        referenced_statutes = len(category.categories_data.get("referenced_statutes", []))
        statutes_compliant = len(category.categories_data.get("statutes_compliant", []))
        percentage =  (statutes_compliant/referenced_statutes)*100 if referenced_statutes else 0
        category_weigh = CategoryWeightage.objects.filter(scoring_model__community=community_id, scoring_model=scoring_model, category=category.category_name.id).last()
        if category.category_name.category_name == 'Milestone Inspections & Structural Integrity Reserve Studies (SIRS)':
            if not (category.community.type in ['COA', 'Co-op'] and category.community.floor and category.community.floor>=3):
                continue
        complaint_status = category.categories_data.get('compliance_status') if category.categories_data and isinstance(category.categories_data, dict) else False
        if category.category_name.category_name == 'Board Member Certification & Education Requirements':
            board_member_valid_count = BoardMember.objects.filter(certificate__isnull=False, community=community_id,continuing_education__gte=timezone.now().date()).exclude(certificate='').count()
            board_member_count = BoardMember.objects.filter(community=community_id).count()
            if board_member_count == board_member_valid_count and board_member_valid_count >= 3:
                    percentage = 100
                    statutes_compliant=referenced_statutes=board_member_count
                    complaint_status = 'compliant'
        if category_weigh:
            weightage = category_weigh.weightage if category_weigh else 0
            calulate_weightage = weightage*(percentage/100)
            category_percentage = (calulate_weightage/category_weightage)*100
            categories_per_details.append({"category_id": category.category_name.id,
                                        "category_percentage": category_percentage,
                                        "referenced_statutes": referenced_statutes,
                                        "complaint_status": complaint_status,
                                        "statutes_compliant": statutes_compliant,
                                        "category_name": category.category_name.category_name})
        else:
            logger.info(f"Category weightage is not present for category {category.category_name.id}, compliance category {category.id}, scoring_model {scoring_model}")
    return categories_per_details


class CategoriesRatingAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]

    def _get_community(self, community_id):
        community_info = get_object_or_404(CommunityInformation, pk=community_id)
        return community_info

    def _update_rating_for_default_model(self, community_id):
        logger.info(f"Updating rating for default scoring model for community: {community_id}")

        scoring_model = CategoriesRating.objects.filter(community_id=community_id).last().scoring_model
        categories_per_details = categories_detail(community_id, scoring_model.id)
        CategoriesRating.objects.filter(scoring_model=scoring_model.id).update(ratings_json=categories_per_details, modified_date=timezone.now())

    def _create_default_model(self, community_id):
        scoring_model = ScoringModel.objects.create(community_id=community_id, title=constants.MESSAGES['DEFAULT_MODEL_TITLE'], description=constants.MESSAGES['DEFAULT_MODEL_DESCRIPTION'], model_type='default', is_applied=True)
        for category in CategoryName.objects.all():
            if category.category_name == 'Milestone Inspections & Structural Integrity Reserve Studies (SIRS)':
                if not (scoring_model.community.type in ['COA', 'Co-op'] and scoring_model.community.floor and scoring_model.community.floor>=3):
                    continue
            CategoryWeightage.objects.create(category=category, scoring_model=scoring_model)
        categories_per_details = categories_detail(community_id, scoring_model.id)
        return CategoriesRating.objects.create(scoring_model=scoring_model, ratings_json=categories_per_details, community_id=community_id)

    def get(self, request, community_id):
        logger.info(f"Calling CategoriesRatingAPIView for community {community_id}")
        try:
            if ScoringModel.objects.filter(community=community_id).exists():
                if CategoriesRating.objects.filter(community=community_id).exists():
                    if ComplianceCategory.objects.filter(community_id=community_id).exists():
                        # last_rating_date = CategoriesRating.objects.filter(community=community_id).last().modified_date
                        # last_compliance_date = CommunityInformation.objects.filter(id=community_id).last().last_compliance_date
                        # if last_rating_date and last_compliance_date and last_rating_date<last_compliance_date:
                        self._update_rating_for_default_model(community_id)
                        return Response(CategoriesRatingSerialzer(CategoriesRating.objects.get(community=community_id)).data)
                    return utils.error_response(
                        message=constants.MESSAGES["ERROR_GENERAL"],
                        errors="Compliance is not done for the community",
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
            elif not ScoringModel.objects.filter(community=community_id, model_type='default').exists() and not ScoringModel.objects.filter(community=community_id, model_type='custom').exists():
                    categories_rating = self._create_default_model(community_id)
                    return Response(CategoriesRatingSerialzer(categories_rating).data)
            data = CategoriesRatingSerialzer(CategoriesRating.objects.get(community=community_id)).data
            return Response(data)
        
        except Exception as e:
            logger.error(f'Exception in CategoriesRatingAPIView for community {community_id}: {e}')
            return utils.error_response(
                        message=constants.MESSAGES["ERROR_GENERAL"],
                        errors=str(e),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

class ApplyScoringModelAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]

    def post(self, request):
        try:
            serializer = ApplyModelSerialzer(data=request.data)
            if not serializer.is_valid():
                logger.info(f"Calling ApplyScoringModelAPIView got exception {serializer.errors}")
                return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

            community_id = serializer.validated_data.get('community_id')
            scoring_model_id = serializer.validated_data.get('scoring_model')

            logger.info(f"Calling ApplyScoringModelAPIView to apply scoring model {scoring_model_id} for community {community_id}")

            scoring_model = get_object_or_404(ScoringModel, id=scoring_model_id)
            categories_per_details = categories_detail(community_id, scoring_model.id)
            categories_rating_qs = CategoriesRating.objects.filter(community=community_id)

            if categories_rating_qs.exists():
                categories_rating_qs.update(
                    scoring_model=scoring_model,
                    ratings_json=categories_per_details
                )
                logger.info(f"Updated existing CategoriesRating for community {community_id}")
            else:
                CategoriesRating.objects.create(
                    community_id=community_id,
                    scoring_model=scoring_model,
                    ratings_json=categories_per_details
                )
                logger.info(f"Created new CategoriesRating for community {community_id}")
            ScoringModel.objects.filter(community=community_id).update(is_applied=False)
            scoring_model.is_applied = True
            scoring_model.save()
            updated_ratings = CategoriesRating.objects.filter(community=community_id)
            return Response(
                CategoriesRatingSerialzer(updated_ratings, many=True).data,
                status=status.HTTP_200_OK
            )
        except Exception as e:
            logger.error(f'Exception in ApplyScoringModelAPIView for community {community_id} and scoring_model {scoring_model_id}: {e}')
            return utils.error_response(
                        message=constants.MESSAGES["ERROR_GENERAL"],
                        errors=str(e),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )

class CategoriesPercentageAPIView(APIView):
    permission_classes = [IsAuthenticated, IsAssociationManager]

    def get(self, request, community_id):
        logger.info(f'calling CategoriesPercentageAPIView for community {community_id}')
        try:
            rating = CategoriesRating.objects.filter(community=community_id).last()
            ratings_json = rating.ratings_json if rating else None
            if ratings_json and isinstance(ratings_json, list):
                print(ratings_json)
                total_percentage = round(sum(item.get("category_percentage", 0) for item in ratings_json), 2)
            else:
                total_percentage = 0
            data = {
                "total_percentage": total_percentage,
                "scoring_model_title": rating.scoring_model.title if rating else None
            }

            serializer = CategoriesPercentageSerializer(data)
            return Response(serializer.data, status=status.HTTP_200_OK)   
        except Exception as e:
            logger.error(f'Exception in CategoriesPercentageAPIView for community {community_id}: {e}')
            return utils.error_response(
                        message=constants.MESSAGES["ERROR_GENERAL"],
                        errors=str(e),
                        status_code=status.HTTP_400_BAD_REQUEST,
                    )
        
