import base64
import json
from datetime import datetime
from rest_framework import serializers
from rest_framework import status
from dateutil.relativedelta import relativedelta
from HOA_Verified import constants, utils
from authentication.models import (
    ClaimCommunityRequest,
    ClaimUploadedDocuments,
    AssignedCommunity,
    Users,
)
from authentication.serializers import UserSerializer,TempEmailCommunity
from .models import AITraining, AdvertisementBanner, AdvertisementLibrary, CommunityDoc, CommunityGroup, CommunityGroupDirectory, CommunityInformation, CommunityVisitorDocument, CommunityVisitorFactCheck, DocType, DocTypeName, Location, RelatorSubscriber, VendorDetail ,VendorMaster,SubVendorType, VendorSubscriber, \
    FloridaStatutesLibrary, ComplianceComments, ScoringModel, CategoryWeightage, ComplianceCategory, CategoriesRating, BoardMember, BoardRequirements
from PIL import Image
from io import BytesIO
from django.utils import timezone
import requests


class DocTypeNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocTypeName
        fields = ["id", "name"]


class LocationSerializer(serializers.ModelSerializer):
    lessthansix = serializers.SerializerMethodField()
    is_subscribed = serializers.SerializerMethodField()
    payment_status = serializers.SerializerMethodField()
    city_sold_out = serializers.SerializerMethodField()


    class Meta:
        model = Location
        fields = ["id", "city", "state", "zip_code", "lessthansix","is_subscribed","payment_status","city_sold_out"]
    
    def get_lessthansix(self, obj):
        count = VendorSubscriber.objects.filter(city=obj, is_active=True, is_subscribed=True).count()
        return count < 6
    
    def get_is_subscribed(self, obj):
        user = getattr(self.context.get("request"), "user", None)
        if not user or not getattr(user, "is_authenticated", False):
            return False

        return VendorSubscriber.objects.filter(
            city=obj,
            user=user,
            is_active=True,
            is_subscribed=True
        ).exists()
    
    def get_payment_status(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)

        if not user or not getattr(user, "is_authenticated", False):
            return None  # Or False, or 'unpaid', etc., based on your app's logic

        subscription = VendorSubscriber.objects.filter(
            city=obj,
            user=user,
            is_active=True,
            is_subscribed=True,
        ).last()

        if subscription:
            return subscription.payment_status

        return None
    
    def get_city_sold_out(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)

        if not user or not getattr(user, "is_authenticated", False):
            return None

        role = getattr(user.role_id, "role_name", None)
        vendor_type = (
            user.sub_vendor.vendor.vendor.lower()
            if user.sub_vendor and user.sub_vendor.vendor and user.sub_vendor.vendor.vendor
            else None
        )

        if role == "Vendor" and vendor_type in ["community_expert", "health"]:
            category = user.sub_vendor

            # 1. Check if ANY user (including current user) has **paid** subscription for city & category
            if VendorSubscriber.objects.filter(
                city=obj,
                category_name=category,
                is_active=True,
                is_subscribed=True,
                payment_status__in=["paid","trial"]
            ).exists():
                return True  

            # 2. Check if CURRENT user has a **30_days_trial** for this city & category
            user_has_trial = VendorSubscriber.objects.filter(
                city=obj,
                user=user,
                category_name=category,
                is_active=True,
                is_subscribed=True,
                payment_status="30days_trial"
            ).exists()

            if user_has_trial:
                return False  

            #  3. Check if OTHER users have **30_days_trial** → sold out for current user
            other_users_have_trial = VendorSubscriber.objects.filter(
                city=obj,
                category_name=category,
                is_active=True,
                is_subscribed=True,
                payment_status__in=["30days_trial","trial"]
            ).exclude(user=user).exists()

            if other_users_have_trial:
                return True 
        return False 



class DocTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocType
        fields = ["id", "name"]


class CommunityDocSerializer(serializers.ModelSerializer):
    doc_type = serializers.PrimaryKeyRelatedField(queryset=DocType.objects.all())
    doc_type_name = serializers.PrimaryKeyRelatedField(
        queryset=DocTypeName.objects.all(), required=False
    )

    doc_type_name_display = serializers.SerializerMethodField()
    doc_type_display = serializers.SerializerMethodField()

    class Meta:
        model = CommunityDoc
        fields = [
            "id",
            "community_id",
            "community_documents",
            "pdf_text",
            "doc_type",
            "doc_type_display",
            "doc_type_name",
            "doc_type_name_display",
            "document_name",
            "created_date",
            "modified_date",
            "version_date",
            "is_rules_verified",
            "category_name",

        ]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if data['version_date']:
            version_date = datetime.strptime(data['version_date'], '%Y-%m-%d')
            data['version_date'] = version_date.strftime('%m/%d/%Y')
        return data
    
    def get_doc_type_display(self, obj):
        return obj.doc_type.name if obj.doc_type else None

    def get_doc_type_name_display(self, obj):
        return obj.doc_type_name.name if obj.doc_type_name else None

    def create(self, validated_data):
        # Handle creation logic for CommunityDoc
        return CommunityDoc.objects.create(**validated_data)

    def update(self, instance, validated_data):
        # Update instance with provided data
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance


class CommunityInformationSerializer(serializers.ModelSerializer):
    location = LocationSerializer(read_only=True)
    advertisement_banners = serializers.SerializerMethodField()
    # Adding Location fields (city, state, zip_code) in the serializer
    community_city = serializers.CharField(
        write_only=True, required=False, allow_blank=True
    )
    community_state = serializers.CharField(write_only=True, required=True)
    community_zip_code = serializers.CharField(
        write_only=True, required=False, allow_blank=True
    )
    place_id = serializers.CharField(
        write_only=True, required=False, allow_blank=True
    )

    application_doc = serializers.FileField(required=False, allow_null=True)
    event_doc = serializers.FileField(required=False, allow_null=True)


    class Meta:
        model = CommunityInformation
        fields = [
            "id",
            "community_name",
            "community_address",
            "community_city",
            "community_state",
            "community_zip_code",
            "place_id",
            "community_overview",
            "community_rule",
            "community_image",
            "type",
            "unit",
            "generated_status",
            "real_estate",
            "health",
            "vendor",
            "reviews",
            "created_date",
            "modified_date",
            "location",
            "owned_by",
            "soft_delete",
            "claim_status",
            "approval_status",
            "is_relator_subscribed",
            "realtor_id",
            "realtor_plan",
            "advertisement_banners",
            "map_url",
            "application_url",
            "is_verified",
            "application_doc",
            "event_doc",
            "event_url",
            "community_vector_ids",
            "blurhash",
            "last_compliance_date",
            "floor"
        ]


    def create(self, validated_data):
        # Extract location data from validated_data
        community_city = validated_data.pop("community_city", None)
        community_state = validated_data.pop("community_state", None)
        community_zip_code = validated_data.pop("community_zip_code", None)
        place_id = validated_data.pop("place_id", None)

        owned_by = validated_data.pop("owned_by", None)
        user = Users.objects.get(id=owned_by)
        user_role = user.get_role() if callable(user.get_role) else user.get_role

        # Get or create the location instance
        location, _ = Location.objects.get_or_create(
            city=community_city, state=community_state, zip_code=community_zip_code,place_id=place_id
        )

        # Determine approval status based on user role
        # user = self.context['request'].user
        validated_data["approval_status"] = (
            "approved" if user.is_superuser else "pending"
        )
        validated_data["generated_status"] = (
            "empty" if user_role == constants.MESSAGES["ASSOCIATION_MANAGER"] else "not_published"
        )
        validated_data["claim_status"] = (
            "1" if user_role == "Association Manager" else "0"
        )

        validated_data["owned_by"] = str(user.id)

        # Create the CommunityInformation instance
        community_info = CommunityInformation.objects.create(
            location=location, **validated_data
        )

        # Automatically create a claim request for "Association Manager" role
        if user_role == "Association Manager":
            ClaimCommunityRequest.objects.create(
                claim_by_current_user_id=user,
                claim_for_community_id=community_info,
                description="",
                status="accept",
            )

        return community_info

    def update(self, instance, validated_data):
        self._update_location(instance, validated_data)
        self._update_application_fields(instance, validated_data)
        self._update_event_fields(instance, validated_data)

        new_community_rule = validated_data.get("community_rule", None)
        if new_community_rule is not None and new_community_rule != instance.community_rule:
            instance.is_verified = True

        # Update all other fields
        for attr, value in validated_data.items():
            if attr in ["application_url", "application_doc", "event_url", "event_doc"]:
                continue
            setattr(instance, attr, value)


        if 'community_image' in validated_data:
            image_file = validated_data['community_image']
            try:
                img = Image.open(image_file)
                img = img.convert("RGB")
                img.thumbnail((64, 64))  # Reduce size for performance
                buffered = BytesIO()
                img.save(buffered, format="PNG")
                img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')
                instance.blurhash = img_str
            except Exception as e:
                print(f"Error generating base64 thumbnail on update: {e}")
        
        instance.save()
        return instance

    def _update_location(self, instance, validated_data):
        community_city = validated_data.pop("community_city", None)
        community_state = validated_data.pop("community_state", None)
        community_zip_code = validated_data.pop("community_zip_code", None)
        place_id = validated_data.pop("place_id", None)

        if not any([community_city, community_state, community_zip_code ,place_id]):
            return

        city = community_city or instance.location.city
        state = community_state or instance.location.state
        zip_code = community_zip_code or instance.location.zip_code
        place_id = place_id or instance.location.place_id

        if (
            instance.location.city != city
            or instance.location.state != state
            or instance.location.zip_code != zip_code
            or instance.location.place_id != place_id
        ):
            location, _ = Location.objects.get_or_create(
                city=city, state=state, zip_code=zip_code , place_id=place_id
            )
            instance.location = location

    def _update_application_fields(self, instance, validated_data):
            application_url = validated_data.get("application_url",None)
            application_doc = validated_data.get("application_doc",None)

            if application_url:
                instance.application_url = application_url
                instance.application_doc = None
            elif application_doc:
                instance.application_doc = application_doc
                instance.application_url = None
            elif "application_url" in validated_data or "application_doc" in validated_data:
                # Explicitly sent empty values — clear both fields
                instance.application_url = None
                instance.application_doc = None 

            instance.save()       

    def _update_event_fields(self, instance, validated_data):

        event_url = validated_data.get("event_url", None)
        event_doc = validated_data.get("event_doc", None)

        if event_url:
            instance.event_url = event_url
            instance.event_doc = None
        elif event_doc:
            instance.event_doc = event_doc
            instance.event_url = None
        elif "event_url" in validated_data or "event_doc" in validated_data:
            # Explicitly sent empty values — clear both fields
            instance.event_url = None
            instance.event_doc = None

        instance.save()


    def get_advertisement_banners(self, obj):
        """ Fetch advertisement banners based on the community's location """
        if not obj.location:
            return []

        advertisement_banners = AdvertisementBanner.objects.filter(
            vendor_subscriber__city=obj.location
        ).select_related('advertisement_library')

        banners_list = []
        for banner in advertisement_banners:
            ad_library = banner.advertisement_library
            banners_list.append({
                "id": banner.id,
                "ads_banner_image": ad_library.ads_banner_image.url if ad_library and ad_library.ads_banner_image else None,
                "ads_banner_url": ad_library.ads_banner_url if ad_library else None,
                "is_selected": banner.is_selected,
            })

        return banners_list


class DocTypeNameSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocTypeName
        fields = ["id", "name"]


class SubVendorTypeSimpleSerializer(serializers.ModelSerializer):
    """Serializer for sub-vendor types without vendor details"""
    class Meta:
        model = SubVendorType
        fields = ["id", "sub_vendor_type"]

class VendorWithSubVendorsSerializer(serializers.ModelSerializer):
    """Serializer for VendorMaster with nested sub-vendors"""
    sub_vendors = serializers.SerializerMethodField()

    class Meta:
        model = VendorMaster
        fields = ["id", "vendor", "sub_vendors"]

    def get_sub_vendors(self, obj):
        # Get filtered sub-vendors from context or fetch from DB
        sub_vendor_types = SubVendorType.objects.filter(vendor=obj).values("id", "sub_vendor_type")
        response = [{"id": sub_vendor["id"], "sub_vendor_type": sub_vendor["sub_vendor_type"]} for sub_vendor in sub_vendor_types]
            
        if str(obj) != "local_vendor":
            other_id = -1
            response.append({"id": other_id, "sub_vendor_type": "Other"})
        return response

class VendorDetailsSerializer(serializers.ModelSerializer):
    sub_vendor = serializers.PrimaryKeyRelatedField(
        queryset=SubVendorType.objects.all()
    )
    main_vendor_name = serializers.SerializerMethodField(read_only=True)
    sub_vendor_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = VendorDetail
        fields = [
            "id",
            "sub_vendor",
            "main_vendor_name",
            "sub_vendor_name",
            "name",
            "address",
            "email",
            "mobile",
            "services",
            "website",
            "city",
            "state",
            "education_details",
            "user_id",
            "sub_vendor_id",
            "vendor_image"
        ]

    def get_main_vendor_name(self, obj):
        # Access the VendorMaster (main vendor) through SubVendorType
        return obj.sub_vendor.vendor.vendor

    def get_sub_vendor_name(self, obj):
        # Access the sub-vendor name
        return obj.sub_vendor.sub_vendor_type

    def create(self, validated_data):
        validated_data.pop("main_vendor_name", None)
        validated_data.pop("sub_vendor_name", None)
        
        sub_vendor = validated_data.get("sub_vendor")
        city = validated_data.get("city")
        
        # Check if the vendor is a local_vendor
        if sub_vendor.vendor.vendor.lower() == "local_vendor":
            existing_vendors_count = VendorDetail.objects.filter(sub_vendor=sub_vendor, city=city).count()
            
            # Allow only 3 vendors per sub_vendor
            if existing_vendors_count >= 3:
                return utils.error_response(
                    message=constants.MESSAGES["MAX_VENDOR_LIMIT_REACHED"],
                    errors=None,
                    status_code=status.HTTP_409_CONFLICT,
                )

        # Create or update logic
        vendor_detail, _ = VendorDetail.objects.get_or_create(
            name=validated_data["name"],
            city=city,
            sub_vendor=sub_vendor,
            defaults=validated_data,
        )

        if "education_details" in validated_data:
            vendor_detail.education_details = validated_data["education_details"]
            vendor_detail.save()

        return vendor_detail

class VendorInfoDetailsSerializer(serializers.ModelSerializer):
    sub_vendor_id = serializers.PrimaryKeyRelatedField(
        queryset=SubVendorType.objects.all(), source="sub_vendor", write_only=True
    )
    class Meta:
        model = VendorDetail
        fields = ["id","name", "sub_vendor_id", "address", "city","mobile","email","user_id", "vendor_image"]


class ClaimCommunityRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimCommunityRequest
        fields = [
            "claim_by_current_user_id",
            "claim_for_community_id",
            "claim_date",
            "status",
            "description",
            "approved_date",
        ]


class ClaimUploadedDocumentsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClaimUploadedDocuments
        fields = ["claim_community_id", "doc_name", "doc_file"]


class ClaimCommunityRequestDocumentSerializer(serializers.ModelSerializer):
    documents = serializers.SerializerMethodField()
    user = serializers.SerializerMethodField()
    user = serializers.SerializerMethodField()
    community = serializers.SerializerMethodField()

    class Meta:
        model = ClaimCommunityRequest
        fields = "__all__"

    def get_documents(self, obj):
        documents = ClaimUploadedDocuments.objects.filter(claim_community_id=obj)
        return ClaimUploadedDocumentsSerializer(documents, many=True).data

    def get_user(self, obj):
        user = obj.claim_by_current_user_id
        return UserSerializer(user).data

    def get_community(self, obj):
        community = obj.claim_for_community_id
        return CommunityInformationSerializer(community).data


class AssignedCommunityCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssignedCommunity
        fields = ["id", "community", "user", "is_deleted"]

    def create(self, validated_data):
        community_id = validated_data["community"]
        user_id = validated_data["user"]

        if AssignedCommunity.objects.filter(
            community_id=community_id, user_id=user_id, is_deleted=False
        ).exists():
            raise serializers.ValidationError(
                {"error": "User is already assigned to this community."}
            )
        else:
            return AssignedCommunity.objects.create(**validated_data)


class AssignedCommunitySerializer(serializers.ModelSerializer):
    community = CommunityInformationSerializer()
    user = UserSerializer()

    class Meta:
        model = AssignedCommunity
        fields = ["id", "community", "user", "is_deleted"]

    def create(self, validated_data):
        community_id = validated_data["community"]
        user_id = validated_data["user"]

        if AssignedCommunity.objects.filter(
            community_id=community_id, user_id=user_id, is_deleted=False
        ).exists():
            raise serializers.ValidationError(
                {"error": "User is already assigned to this community."}
            )
        else:
            return AssignedCommunity.objects.create(**validated_data)


class CommunityVisitorDocumentSerializer(serializers.ModelSerializer):
    community = serializers.SerializerMethodField()

    class Meta:
        model = CommunityVisitorDocument
        fields = [
            "id",
            "document_name",
            "community",
            "city",
            "visitor_file",
            "approval_status",
        ]

    def get_community(self, obj):
        # Return only the community name
        return obj.community.community_name if obj.community else None


class CommunityVisitorFactCheckSerializer(serializers.ModelSerializer):
    community = serializers.SerializerMethodField()

    class Meta:
        model = CommunityVisitorFactCheck
        fields = ["id", "fact_check", "community", "approval_status"]

    def get_community(self, obj):
        # Return only the community name
        return obj.community.community_name if obj.community else None


class AITrainingSerializer(serializers.ModelSerializer):

    class Meta:
        model = AITraining
        fields = "__all__"

class TempEmailSerializer(serializers.ModelSerializer):
    user_details = serializers.SerializerMethodField()
    class Meta:
        model = TempEmailCommunity
        fields = ['id','email', 'is_assigned','user_details']
    
    def get_user_details(self, obj):
        if obj.assigned_user:  # Check if assigned_user is not None
            return UserSerializer(obj.assigned_user).data
        return None 


class RealtorProfileSerializer(serializers.ModelSerializer):
    role_name = serializers.CharField(source='role_id.role_name', read_only=True)
    ads_banner_image = serializers.SerializerMethodField()
    ads_banner_url = serializers.SerializerMethodField()
    
    class Meta:
        model = Users
        fields = ['id','first_name', 'last_name', 'brokerage_name', 'address', 'email', 'phone_number', 'real_estate_website_url', 'city', 'state', 'image', 'role_id', 'role_name','ads_banner_image','ads_banner_url']

    def get_ads_banner_image(self, obj):
        community_id = self.context.get('community_id')
        subscriber = RelatorSubscriber.objects.filter(user=obj, is_subscribed=True,community_id=community_id).first()
        return subscriber.ads_banner_image.url if subscriber and subscriber.ads_banner_image else None

    def get_ads_banner_url(self, obj):
        community_id = self.context.get('community_id')
        subscriber = RelatorSubscriber.objects.filter(user=obj, is_subscribed=True , community_id=community_id).first()
        return subscriber.ads_banner_url if subscriber else None    

class VendorSubscriberSerializer(serializers.ModelSerializer):
    class Meta:
        model = VendorSubscriber
        fields = ["id", "user_id", "payment_status", "is_subscribed"]


class AdvertisementLibrarySerializer(serializers.ModelSerializer):
    class Meta:
        model = AdvertisementLibrary
        fields = ["id", "ads_banner_image", "ads_banner_url","user_id", "blur_ads_banner"]


class AdvertisementBannerSerializer(serializers.ModelSerializer):
    vendor_subscriber = VendorSubscriberSerializer(read_only=True)

    # Accept ID for writing
    advertisement_library_id = serializers.PrimaryKeyRelatedField(
        source="advertisement_library",
        queryset=AdvertisementLibrary.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )

    # Return nested object for reading
    advertisement_library = AdvertisementLibrarySerializer(read_only=True)

    class Meta:
        model = AdvertisementBanner
        fields = [
            "id",
            "is_selected",
            "vendor_subscriber",
            "advertisement_library_id",
            "advertisement_library",
        ]
        extra_kwargs = {
            "vendor_subscriber": {"read_only": True},
        }

    def create(self, validated_data):
        vendor_subscriber = validated_data.get('vendor_subscriber')
        AdvertisementBanner.objects.filter(vendor_subscriber=vendor_subscriber).delete()
        return AdvertisementBanner.objects.create(**validated_data)

    def update(self, instance, validated_data):
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        return instance

class CommunityGroupDirectorySerializer(serializers.ModelSerializer):
    community = serializers.SerializerMethodField()  
    class Meta:
        model = CommunityGroupDirectory
        fields = ["id", "community"] 

    def get_community(self, obj):
        """Fetch community name, unit type, state, and city"""
        if obj.community:
            location = obj.community.location 
            return {
                "id": obj.community.id,
                "name": obj.community.community_name or "",
                "type": obj.community.type or "",
                "unit": obj.community.unit or "",
                "state": location.state if location else None,
                "city": location.city if location else None,
                "image": obj.community.community_image.url if obj.community.community_image else None,
                "blurhash": obj.community.blurhash
            }
        return None

class  CommunityGroupSerializer(serializers.ModelSerializer):
    communities = CommunityGroupDirectorySerializer(source="communities_group", many=True, read_only=True)  

    class Meta:
        model = CommunityGroup
        fields = ["id", "name", "user", "is_default", "communities"]

class RelatorSubscriberSerializer(serializers.ModelSerializer):
      class Meta:
        model = RelatorSubscriber
        fields = '__all__'

class ComplianceCategorySerializer(serializers.ModelSerializer):
    category_name_display = serializers.CharField(source='category_name.category_name', read_only=True)
    compliance = serializers.SerializerMethodField()
    visible = serializers.SerializerMethodField()
    compliance_requirement = serializers.CharField(source='category_name.compliance_requirement', read_only=True)
    
    class Meta:
        model = ComplianceCategory
        fields = ['community', 'category_name', 'category_name_display', 'compliance', 'visible', 'compliance_requirement']
        
    def get_compliance(self, obj):
        if obj.category_name.category_name == 'Board Member Certification & Education Requirements':
            board_member_valid_count = BoardMember.objects.filter(certificate__isnull=False, community=obj.community.id,continuing_education__gte=timezone.now().date()).exclude(certificate='').count()
            board_member_count = BoardMember.objects.filter(community=obj.community.id).count()
            if not (board_member_count == board_member_valid_count and board_member_valid_count >= 3):
                return False
            return "compliant"
        return obj.categories_data.get('compliance_status') if obj.categories_data and isinstance(obj.categories_data, dict) else False
    
    def get_visible(self, obj):
        if obj.category_name.category_name == 'Milestone Inspections & Structural Integrity Reserve Studies (SIRS)' and   obj.community.type in ['COA', 'Co-op'] and obj.community.floor and obj.community.floor>=3:
            return True

        if obj.category_name.category_name == 'Milestone Inspections & Structural Integrity Reserve Studies (SIRS)':
            return False

        return True

class ComplianceCategoryDetailsSerializer(serializers.ModelSerializer):
    category_name_display = serializers.CharField(source='category_name.category_name', read_only=True)
    compliance_requirement = serializers.CharField(source='category_name.compliance_requirement', read_only=True)
    non_compliance_text = serializers.CharField(source='category_name.non_compliance_text', read_only=True)
    
    class Meta:
        model = ComplianceCategory
        fields = ['community', 'category_name', 'category_name_display', 'compliance_requirement', 'categories_data', 'non_compliance_text']

class FloridaChaptersSerializer(serializers.ModelSerializer):
    data = serializers.SerializerMethodField() 
    
    class Meta:
        model = FloridaStatutesLibrary
        fields =  ['data'] 
        
    def get_data(self, obj):
        try:
            if isinstance(obj, FloridaStatutesLibrary):
                return json.loads(obj.florida_content)
            elif isinstance(obj, dict):
                return obj
            return {}
        except (TypeError, json.JSONDecodeError):
            return {}

class ComplianceCommentsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ComplianceComments
        fields = ['id', 'compliance_category', 'user_type', 'community', 'comment', 'created_date', 'modified_date']
        

class CategoryWeightageSerializer(serializers.ModelSerializer):
    id = serializers.UUIDField(required=False)
    category_name = serializers.SerializerMethodField()
    class Meta:
        model = CategoryWeightage
        fields = ['id', 'category', 'weightage', 'category_name']

    def get_category_name(self, obj):
        return obj.category.category_name

class ScoringModelListSerializer(serializers.ModelSerializer):
    is_applied =  serializers.SerializerMethodField()

    class Meta:
        model = ScoringModel
        fields = ['id', 'community', 'title', 'description', 'is_applied']

    def get_is_applied(self, obj):
        return CategoriesRating.objects.filter(scoring_model=obj.id).exists()

class ScoringModelSerializer(serializers.ModelSerializer):
    category_weightages = CategoryWeightageSerializer(many=True, write_only=True, required=False)
    category_weightages_response = CategoryWeightageSerializer(source='weightages', many=True, read_only=True)
    
    class Meta:
        model = ScoringModel
        fields = ['id', 'community', 'title', 'description', 'category_weightages', 'category_weightages_response']

    def create(self, validated_data):
        category_data = validated_data.pop('category_weightages')
        validated_data['model_type'] = 'custom'
        scoring_model = ScoringModel.objects.create(**validated_data)
        for item in category_data:
            CategoryWeightage.objects.create(scoring_model=scoring_model, **item)
        return scoring_model
    
    def update(self, instance, validated_data):
        category_data = validated_data.pop('category_weightages', [])

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        for item in category_data:
            CategoryWeightage.objects.filter(id=item.get('id')).update(
                category=item.get('category').id,
                weightage=item.get('weightage')
            )
        return instance

    def to_representation(self, instance):
        rep = super().to_representation(instance)
        rep['category_weightages'] = rep.pop('category_weightages_response')
        return rep
    
class CategoriesRatingSerialzer(serializers.ModelSerializer):
    class Meta:
        model = CategoriesRating
        fields = ['id', 'scoring_model', 'community', 'ratings_json']


class ApplyModelSerialzer(serializers.Serializer):
    scoring_model = serializers.UUIDField()
    community_id = serializers.UUIDField()

class CategoriesPercentageSerializer(serializers.Serializer):
    total_percentage = serializers.FloatField()
    scoring_model_title = serializers.CharField()

class BoardMemberAddedSerializer(serializers.Serializer):
    email = serializers.EmailField()
    community_id = serializers.UUIDField()

class BoardMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(write_only=True, required=False)
    community_id = serializers.UUIDField(write_only=True, required=False)
    first_name = serializers.CharField(write_only=True, required=False)
    last_name = serializers.CharField(write_only=True, required=False)
    address = serializers.CharField(write_only=True, required=False)
    phone_number = serializers.CharField(write_only=True, required=False)

    user = serializers.SerializerMethodField(read_only=True)
    certificate_expired = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = BoardMember
        fields = [
            'id', 'email', 'community_id', 'first_name', 'last_name', 'address', 'phone_number',
            'member_type', 'ownership', 'certificate', 'certification_date', 'continuing_education', 'residence_status',
            'certificate_expired', 'user'
        ]

    def get_user(self, obj):
        if obj.user:
            return {
                'first_name': obj.user.first_name,
                'last_name': obj.user.last_name,
                'email': obj.user.email,
                'address': obj.user.address,
                'phone_number': obj.user.phone_number
            }
        return None

    def get_certificate_expired(self, obj):
        if obj.certificate and obj.continuing_education and obj.continuing_education>=timezone.now().date():
            return False
        return True

    def validate(self, attrs):
        if self.context.get('request').method != 'POST':
            return attrs 

        email = attrs['email']
        community_id = attrs['community_id']
        community = CommunityInformation.objects.filter(id=community_id).first()
        if not community: 
            raise serializers.ValidationError("Community not found with the given community_id")
        user = Users.objects.filter(email=email).first()
        if not user:
            user = Users.objects.create(
                email=email,
                community_id=community,
                first_name=attrs.get('first_name', ''),
                last_name=attrs.get('last_name', ''),
                address=attrs.get('address', ''),
                phone_number=attrs.get('phone_number', ''),
            )
        elif BoardMember.objects.filter(user=user).exists():
            raise serializers.ValidationError("Board member already exists for this user.")

        attrs['user'] = user
        if attrs.get('certification_date'):
            attrs['continuing_education'] = attrs['certification_date'] + relativedelta(years=1)
        return attrs

    def create(self, validated_data):
        for field in ['email', 'first_name', 'last_name', 'address', 'phone_number']:
            validated_data.pop(field, None)
        return BoardMember.objects.create(**validated_data)

    def update(self, instance, validated_data):
        email = validated_data.pop('email', None)
        first_name = validated_data.pop('first_name', None)
        last_name = validated_data.pop('last_name', None)
        address = validated_data.pop('address', None)
        phone_number = validated_data.pop('phone_number', None)
        
        certification_date = validated_data.get('certification_date')
        if certification_date:
            validated_data['continuing_education'] = certification_date + relativedelta(years=1)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        user = instance.user
        if user:
            if first_name is not None:
                user.first_name = first_name
            if last_name is not None:
                user.last_name = last_name
            if address is not None:
                user.address = address
            if phone_number is not None:
                user.phone_number = phone_number
            user.save()

        return instance

class BoardRequirementsSerializer(serializers.ModelSerializer):
    class Meta:
        model = BoardRequirements
        fields = '__all__'