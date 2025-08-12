import uuid
from django.db import models
from authentication.models import BaseModel,Users
from django.core.validators import MinValueValidator, MaxValueValidator

class Location(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    city = models.CharField(max_length=255, null=True, blank=True)
    state = models.CharField(max_length=255, null=True, blank=True)
    zip_code = models.CharField(max_length=20, null=True, blank=True)
    place_id = models.CharField(max_length=255, null=True, blank=True, unique=True)


    def __str__(self):
        return f"{self.city}, {self.state} {self.zip_code} {self.place_id}"
    
    class Meta:
        indexes = [
            models.Index(fields=['city', 'state']),
        ]
    
class CommunityInformation(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community_name = models.CharField(max_length=255, null=True, blank=True)  
    community_address = models.CharField(max_length=1000, null=True, blank=True) 
    # community_city = models.CharField(max_length=1000, null=True, blank=True) 
    
    # Claim status with binary choices
    CLAIM_STATUS_CHOICES = [
        ('0', 'Not Assigned'),
        ('1', 'Approved'),
        ('2', 'Requested'),
        ('3', 'Rejected'),
    ]

    # Approval status in creation of a new community based on the user_role
    APPROVAL_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    
    # Publish status in community details
    PUBLISH_STATUS_CHOICES = [
        ('empty', 'Empty'),
        ('not_approved', 'Not approved'),
        ('not_published', 'Not published'),
        ('published', 'Published'),
    ]
    
    # ForeignKey to Location model
    location = models.ForeignKey(
        Location, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True,
        related_name='communities'
    )
    
    community_overview = models.TextField(null=True, blank=True) 
    community_rule = models.JSONField(null=True, blank=True)
    community_image = models.ImageField(upload_to='hoa_images/', max_length=1000, null=True, blank=True)
    type = models.CharField(null=True, blank=True)
    unit = models.CharField(null=True, blank=True)
    real_estate = models.TextField(null=True, blank=True)
    health = models.TextField(null=True, blank=True)
    vendor = models.TextField(null=True, blank=True)
    reviews = models.TextField(null=True, blank=True)
    owned_by = models.CharField(null=True, blank=True)
    claim_status = models.CharField(
        max_length=1,
        choices=CLAIM_STATUS_CHOICES,
        default='0',  # Default value set to '0'
        null=True,
        blank=True
    )
    soft_delete = models.BooleanField(default=False, null=True, blank=True)
    approval_status = models.CharField(max_length=255, choices=APPROVAL_STATUS_CHOICES, null=True, blank=True)
    generated_status = models.CharField(max_length=255, choices=PUBLISH_STATUS_CHOICES, default='empty', null=True, blank=True)
    is_relator_subscribed = models.BooleanField(default=False, null=True, blank=True)
    realtor_id = models.ForeignKey(Users, on_delete=models.SET_NULL, null=True, blank=True, related_name='realtor_id')
    realtor_plan = models.CharField(max_length=255, null=True, blank=True)
    map_url = models.CharField(max_length=255, null=True, blank=True)
    application_url = models.CharField(max_length=255, null=True, blank=True)
    application_doc = models.FileField(upload_to='application_doc/', max_length=1000, null=True, blank=True)
    event_url = models.CharField(max_length=255, null=True, blank=True)
    event_doc = models.FileField(upload_to='event_doc/', max_length=1000, null=True, blank=True)
    is_verified = models.BooleanField(default=False, null=True, blank=True)
    community_vector_ids = models.UUIDField(null=True, blank=True)  # Store vector IDs as a list of strings
    blurhash = models.TextField(blank=True, null=True)  # Store blurhash as a string
    last_compliance_date =  models.DateTimeField(blank=True, null=True)
    floor = models.IntegerField(blank=True, null=True)

    def delete(self, *args, **kwargs):
        # Instead of deleting, we mark the object as soft_deleted
        self.soft_delete = True
        self.save()
        
    def __str__(self):
        return self.community_name
    
    class Meta:
        indexes = [
            models.Index(fields=['community_name']),
            models.Index(fields=['claim_status']),
            models.Index(fields=['owned_by']),
            models.Index(fields=['soft_delete']),
            models.Index(fields=['approval_status']),
            models.Index(fields=['generated_status']),
        ]
    
class DocType(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)  

    def __str__(self):
        return self.name
    
class DocTypeName(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=1000, unique=True)  

    def __str__(self):
        return self.name
    
class CommunityDoc(BaseModel): 
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community_id = models.ForeignKey(
        CommunityInformation, 
        on_delete=models.CASCADE,  
        related_name='community_docs', 
    )
    doc_type = models.ForeignKey(
        DocType,  
        on_delete=models.CASCADE,  
        null=True, 
        blank=True,
        related_name='documents'  
    )
    doc_type_name = models.ForeignKey(  # New field to reference DocTypeName
        DocTypeName,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='doc_type_name'
    )
    
    # Processing Status Choices
    PROCESSING_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('success', 'Success'),
        ('failed', 'Failed'),
    ]
    
    processing_status = models.CharField(
        max_length=30,
        choices=PROCESSING_STATUS_CHOICES,
        default='pending',
        null=True,
        blank=True
    )
    community_documents = models.FileField(upload_to='hoa_documents/', max_length=1000, null=True, blank=True)
    pdf_text = models.TextField(blank=True, null=True) 
    document_uploaded_by = models.ForeignKey('authentication.Users', on_delete=models.CASCADE, null=True, blank=True, related_name='document_uploaded_by')
    document_name = models.CharField(max_length=255, null=True, blank=True)
    is_rules_verified = models.BooleanField(default=False, null=True, blank=True)
    version_date = models.DateField(null=True, blank=True)
    category_name = models.CharField(max_length=255, null=True, blank=True)  # e.g., "rules," "application," "event"
    vector_id = models.JSONField(null=True, blank=True)
    ocr_details = models.TextField(blank=True, null=True)
    compliance_categorised_document = models.TextField(blank=True, null=True)
    rules_categorised = models.TextField(blank=True, null=True)
    
    def __str__(self):
        return f"Document for {self.community_id.community_name}"  

class VendorMaster(BaseModel):
    vendor = models.CharField(max_length=100, unique=True)  # e.g., "local vendor," "health vendor," "education vendor"

    def __str__(self):
        return self.vendor

class SubVendorType(BaseModel):
    vendor = models.ForeignKey(VendorMaster, on_delete=models.CASCADE, related_name='sub_types')
    sub_vendor_type = models.CharField(max_length=100)  # e.g., "doctor_clinics," "hospitals," "pharmacies"
    parents = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children'
    )  # Self-referential foreign key for hierarchical structure

    def __str__(self):
        return self.sub_vendor_type

class VendorDetail(BaseModel):
    sub_vendor = models.ForeignKey(SubVendorType, on_delete=models.CASCADE, related_name='vendors')
    name = models.CharField(max_length=255, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    email = models.EmailField(max_length=255, null=True, blank=True)
    mobile = models.CharField(max_length=20, null=True, blank=True)  
    services = models.CharField(max_length=255, null=True, blank=True)
    website = models.URLField(max_length=255, null=True, blank=True)
    state = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=255, null=True, blank=True)
    education_details = models.JSONField(null=True, blank=True)
    user_id = models.ForeignKey(Users, on_delete=models.SET_NULL, null=True, blank=True, related_name='vendor_details')
    vendor_image = models.ImageField(upload_to='vendor_images/', max_length=1000, null=True, blank=True)

    def __str__(self):
        return self.name if self.name else 'Unnamed Vendor'
    
class CommunityVisitorDocument(BaseModel):
    APPROVAL_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    document_name = models.CharField(max_length=200)
    community = models.ForeignKey(to='community.CommunityInformation', on_delete=models.CASCADE)
    city = models.CharField(max_length=200)
    visitor_file = models.FileField(upload_to='visitor_file')
    approval_status = models.CharField(max_length=200,  choices=APPROVAL_STATUS_CHOICES, default="pending")
    
class CommunityVisitorFactCheck(BaseModel):
    APPROVAL_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]
    community = models.ForeignKey(to='community.CommunityInformation', on_delete=models.CASCADE)
    fact_check = models.TextField()
    approval_status = models.CharField(max_length=200,  choices=APPROVAL_STATUS_CHOICES, default="pending")
    
class AITraining(BaseModel):
    purpose = models.CharField(max_length=200)
    
    text = models.TextField(null=True, blank=True)
    document = models.FileField(upload_to='AITraining/', null=True, blank=True)
    url = models.URLField(null=True, blank=True)
    
    final_text = models.TextField(null=True, blank=True)
    user = models.ForeignKey(to ='authentication.Users', on_delete=models.SET_NULL, null=True, blank=True)


class VisitorTrack(models.Model):
    ip_address = models.GenericIPAddressField(unique=True)
    first_visit = models.DateTimeField(auto_now_add=True)
    last_visit = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.ip_address} - {self.visit_count} visits"


class RelatorSubscriber(BaseModel):
    status_choices = [("active", "Active"), ("canceled", "Canceled"), ("paid", "Paid"), ("trial", "Trial"), ("30days_trial", "30 Days Trial")]
    user = models.ForeignKey(
        to="authentication.Users",
        on_delete=models.CASCADE,
        related_name="relator_users",
    )
    community = models.ForeignKey(
        to="community.CommunityInformation",
        on_delete=models.CASCADE,
        null=True,
        related_name="relator_subscribed_community",
    )
    product_id = models.CharField(max_length=255)
    is_subscribed = models.BooleanField(default=False)
    subscribe_startdate = models.DateTimeField(null=True, blank=True)
    next_billing_date = models.DateTimeField(null=True, blank=True)
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(max_length=50, choices=status_choices)
    stripe_subscription_id = models.CharField(max_length=255, null=True, blank=True)
    ads_banner_image = models.ImageField(upload_to='realtor_ads_banner/', max_length=1000, null=True, blank=True) 
    ads_banner_url = models.URLField(null=True, blank=True)
    product_name = models.CharField(max_length=255, null=True, blank=True)
    

class VendorSubscriber(BaseModel):
    status_choices = [("active", "Active"), ("canceled", "Canceled"), ("paid", "Paid"), ("trial", "Trial"), ("30days_trial", "30 Days Trial")]
    user = models.ForeignKey(
        to="authentication.Users",
        on_delete=models.CASCADE,
        related_name="vendor_users",
    )
    city = models.ForeignKey(
        Location,
        on_delete=models.CASCADE,
        null=True,
        related_name="vendor_subscribed_city",
    )
    product_id = models.CharField(max_length=255)
    is_subscribed = models.BooleanField(default=False)
    subscribe_startdate = models.DateTimeField(null=True, blank=True)
    next_billing_date = models.DateTimeField(null=True, blank=True)
    payment_amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_status = models.CharField(max_length=50, choices=status_choices)
    stripe_subscription_id = models.CharField(max_length=255, null=True, blank=True)
    product_name = models.CharField(max_length=255, null=True, blank=True)
    category_name = models.CharField(max_length=255, null=True, blank=True)
        
    
    
class RealtorServiceProvider(BaseModel):
    user = models.ForeignKey(
        to="authentication.Users",
        on_delete=models.CASCADE,
        related_name="realtor_service_provider",
    )
    sub_vendor = models.ForeignKey(SubVendorType, on_delete=models.CASCADE, related_name='realtor_vendors')
    name = models.CharField(max_length=255, null=True, blank=True)
    address = models.TextField(null=True, blank=True)
    email = models.EmailField(max_length=255, null=True, blank=True)
    mobile = models.CharField(max_length=20, null=True, blank=True)  
    services = models.CharField(max_length=255, null=True, blank=True)
    website = models.URLField(max_length=255, null=True, blank=True)
    state = models.CharField(max_length=255, null=True, blank=True)
    city = models.CharField(max_length=255, null=True, blank=True)
    vendor_image = models.ImageField(upload_to='vendor_images/', max_length=1000, null=True, blank=True)


class AdvertisementLibrary(BaseModel):
    user = models.ForeignKey(
        to="authentication.Users",
        on_delete=models.CASCADE,
        related_name="user_banners",
        null=True, blank=True
    )
    vendor_subscriber = models.ForeignKey(
    VendorSubscriber,
    on_delete=models.CASCADE,
    related_name="advertisement_banners",
    null=True,
    blank=True
)
    ads_banner_image = models.ImageField(upload_to='ads_banner/', max_length=1000, null=True, blank=True) 
    ads_banner_url = models.URLField(null=True, blank=True)
    blur_ads_banner = models.TextField(null=True, blank=True)


class  AdvertisementBanner(BaseModel):
    vendor_subscriber = models.OneToOneField(VendorSubscriber, on_delete=models.CASCADE,null=True,blank=True, related_name="vendor")
    advertisement_library = models.ForeignKey(AdvertisementLibrary, on_delete=models.SET_NULL, null=True, blank=True, related_name='banners')
    is_selected = models.BooleanField(default=False)


class CommunityGroup(BaseModel):
    name = models.CharField(max_length=255, null=True, blank=True)
    user = models.ForeignKey(
        to="authentication.Users",
        on_delete=models.CASCADE,
        related_name="community_group",
    )
    is_default = models.BooleanField(default=False) 

class CommunityGroupDirectory(BaseModel):
    group = models.ForeignKey(CommunityGroup, on_delete=models.CASCADE, related_name='communities_group')
    community = models.ForeignKey(
        to="community.CommunityInformation",
        on_delete=models.CASCADE,
        null=True,
        related_name="group_community_directory",
    )

class FloridaStatutesLibrary(BaseModel):
    florida_content = models.TextField(blank=True)

class FloridaStatutesChaptersData(BaseModel):
    chapter_number = models.CharField(max_length=25, null=True, blank=True, unique=True)
    chapter_data = models.TextField(null=True, blank=True)
    
    def __str__(self):
        return f"{self.chapter_number} - {self.chapter_data}"    
    

class CategoryName(BaseModel):
    category_name = models.CharField(max_length=255, unique=True)
    compliance_requirement = models.TextField(null=True, blank=True)
    non_compliance_text = models.TextField(null=True, blank=True)

    def __str__(self):
        return self.category_name


class ComplianceCategory(BaseModel):
    community = models.ForeignKey(
        to="community.CommunityInformation",
        on_delete=models.CASCADE,
        null=True,
        related_name="compliance_category",
    )
    category_name = models.ForeignKey(CategoryName, on_delete=models.CASCADE)
    categories_data = models.JSONField(null=True, blank=True)
    raw_response_data = models.JSONField(null=True, blank=True)

    def __str__(self):
        return f"{self.community} - {self.category_name}"


class ComplianceComments(BaseModel):
    USER_TYPE_CHOICES = (
        ('admin', 'Admin'),
        ('attorney', 'Attorney'),
    )

    compliance_category = models.ForeignKey(ComplianceCategory, on_delete=models.CASCADE, related_name='comments')
    user_type = models.CharField(max_length=20, choices=USER_TYPE_CHOICES)
    community = models.ForeignKey(to="community.CommunityInformation", null=True, on_delete=models.CASCADE)
    comment = models.TextField()

    def __str__(self):
        return f"{self.user_type} - {self.compliance_category} ({self.community})"
    
class ScoringModel(BaseModel):
    MODEL_TYPE_CHOICES = (
        ('default', 'default'),
        ('custom', 'custom'),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(
        CommunityInformation, 
        on_delete=models.CASCADE,  
        related_name='scoring_models'
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    model_type = models.CharField(max_length=20, choices=MODEL_TYPE_CHOICES, default='default')
    is_applied = models.BooleanField(default=False)

    def __str__(self):
        return self.title


class CategoryWeightage(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    scoring_model = models.ForeignKey(
        ScoringModel, 
        on_delete=models.CASCADE,  
        related_name='weightages'
    )
    category = models.ForeignKey(CategoryName, on_delete=models.CASCADE)
    weightage = models.IntegerField(default=100, validators=[MinValueValidator(0), MaxValueValidator(100)])


class CategoriesRating(BaseModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    community = models.ForeignKey(
        CommunityInformation, 
        on_delete=models.CASCADE,  
        related_name='category_ratings'
    )
    scoring_model = models.ForeignKey(
        ScoringModel, 
        on_delete=models.CASCADE,  
        related_name='ratings'
    )
    ratings_json = models.JSONField()


class BoardMember(BaseModel):
    MEMBER_TYPE_CHOICES = (
        ('board_member', 'Board Member(for all non-officer directors)'),
        ('president', 'President'),
        ('vice_president', 'Vice President'),
        ('secretary', 'Secretary'),
        ('treasurer', 'Treasurer'),
    )

    RESIDENCE_STATUS_TYPE_CHOICES = (
        ('full_time', 'Full Time'),
        ('seasonal', 'Seasonal')
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(Users, on_delete=models.CASCADE, related_name='board_member')
    member_type = models.CharField(max_length=20, choices=MEMBER_TYPE_CHOICES, default='board_member')
    residence_status = models.CharField(max_length=20, choices=RESIDENCE_STATUS_TYPE_CHOICES, default='full_time')
    ownership = models.IntegerField(null=True, blank=True)
    certificate = models.FileField(upload_to='certificate/', max_length=1000, null=True, blank=True)
    certification_date = models.DateField(null=True, blank=True)
    continuing_education = models.DateField(null=True, blank=True)
    community = models.ForeignKey(
        CommunityInformation, 
        on_delete=models.CASCADE,  
        related_name='board_member',
        null=True
    )
    
class BoardRequirements(BaseModel):
    REQUIREMENTS_TYPE_CHOICES = (
        ('requirements', 'Requirements'),
        ('classes_url', 'Classes Url')
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requirements = models.TextField(null=True, blank=True)
    certification_classes = models.TextField(null=True, blank=True)
    type = models.CharField(max_length=20, choices=REQUIREMENTS_TYPE_CHOICES, null=True, blank=True)
    

