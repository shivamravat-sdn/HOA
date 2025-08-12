from django.contrib import admin
from .models import *


# Register the Location model
class LocationAdmin(admin.ModelAdmin):
    list_display = ("city", "state", "zip_code")
    search_fields = ("city", "state", "zip_code")


admin.site.register(Location, LocationAdmin)


# Register the CommunityInformation model
class CommunityInformationAdmin(admin.ModelAdmin):
    list_display = (
        "community_name",
        "location",
        "owned_by",
        "created_date",
        "modified_date",
    )
    search_fields = ("community_name", "location__city", "location__state")
    list_filter = ("location",)


admin.site.register(CommunityInformation, CommunityInformationAdmin)


# Register the DocType model
class DocTypeAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


admin.site.register(DocType, DocTypeAdmin)


# Register the DocTypeName model
class DocTypeNameAdmin(admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


admin.site.register(DocTypeName, DocTypeNameAdmin)


# Register the CommunityDoc model
class CommunityDocAdmin(admin.ModelAdmin):
    list_display = (
        "community_id",
        "doc_type",
        "doc_type_name",
        "community_documents",
        "created_date",
        "modified_date",
    )
    search_fields = (
        "community_id__community_name",
        "doc_type__name",
        "doc_type_name__name",
    )
    list_filter = ("community_id", "doc_type", "doc_type_name")


admin.site.register(CommunityDoc, CommunityDocAdmin)


# VendorMaster Admin
class VendorMasterAdmin(admin.ModelAdmin):
    list_display = ("id", "vendor")
    search_fields = ("vendor",)
    list_filter = ("vendor",)


admin.site.register(VendorMaster, VendorMasterAdmin)


# SubVendorType Admin
class SubVendorTypeAdmin(admin.ModelAdmin):
    list_display = ("id", "vendor", "sub_vendor_type","parents")
    search_fields = ("sub_vendor_type",)
    list_filter = ("vendor",)


admin.site.register(SubVendorType, SubVendorTypeAdmin)


# VendorDetail Admin
class VendorDetailAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "sub_vendor", "email", "city")
    search_fields = ("name", "email", "city")
    list_filter = ("sub_vendor", "city")
    raw_id_fields = ("sub_vendor",)


admin.site.register(VendorDetail, VendorDetailAdmin)

admin.site.register(CommunityVisitorDocument)
admin.site.register(AITraining)


class RelatorSubscriberAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "community",
        "product_id",
        "is_subscribed",
        "subscribe_startdate",
        "next_billing_date",
        "payment_amount",
        "payment_status",
    )
    search_fields = ("user__email", "community__community_name", "product_id")
    list_filter = ("is_subscribed", "payment_status", "community")
    raw_id_fields = ("user", "community")


admin.site.register(RelatorSubscriber, RelatorSubscriberAdmin)

class RealtorServiceProviderAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "sub_vendor",
        "name",
        "email",
        "mobile",
    )
    search_fields = ("user__email", "sub_vendor__sub_vendor_type", "name")
    list_filter = ("sub_vendor", "name")
    raw_id_fields = ("user", "sub_vendor")


admin.site.register(RealtorServiceProvider, RealtorServiceProviderAdmin)

class AdvertisementBannerAdmin(admin.ModelAdmin):
    list_display = (
        "vendor_subscriber",
        "is_selected",
        "get_ads_banner_image",
        "get_ads_banner_url",
    )
    search_fields = ("vendor_subscriber__user__email",)
    list_filter = ("is_selected",)
    raw_id_fields = ("vendor_subscriber",)

    def get_ads_banner_image(self, obj):
        if obj.advertisement_library and obj.advertisement_library.ads_banner_image:
            return obj.advertisement_library.ads_banner_image.url
        return "-"
    get_ads_banner_image.short_description = "Banner Image"

    def get_ads_banner_url(self, obj):
        return obj.advertisement_library.ads_banner_url if obj.advertisement_library else "-"
    get_ads_banner_url.short_description = "Banner URL"

admin.site.register(AdvertisementBanner, AdvertisementBannerAdmin)


class VendorSubscriberAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "city",
        "product_id",
        "is_subscribed",
        "subscribe_startdate",
        "next_billing_date",
        "payment_amount",
        "payment_status",
    )
    search_fields = ("user__email", "product_id", "payment_status")
    list_filter = ("is_subscribed", "payment_status", "city")
    raw_id_fields = ("user", "city")

admin.site.register(VendorSubscriber, VendorSubscriberAdmin)

class AdvertisementLibraryAdmin(admin.ModelAdmin):
    list_display = (
        "user",
        "vendor_subscriber",
        "ads_banner_image",
        "ads_banner_url"
    )


admin.site.register(AdvertisementLibrary ,AdvertisementLibraryAdmin)

class FloridaStatutesChaptersDataAdmin(admin.ModelAdmin):
    list_display = (
        "chapter_number",
        "chapter_data",
    )
    
admin.site.register(FloridaStatutesChaptersData, FloridaStatutesChaptersDataAdmin)


class FloridaStatutesLibraryAdmin(admin.ModelAdmin):
    list_display = ('id', 'florida_content', 'created_date', 'is_active')
    search_fields = ('florida_content',)
    list_filter = ('is_active', 'created_date')
    ordering = ('-created_date',)

admin.site.register(FloridaStatutesLibrary, FloridaStatutesLibraryAdmin)


@admin.register(CategoryName)
class CategoryNameAdmin(admin.ModelAdmin):
    list_display = ('id', 'category_name', 'created_date', 'is_active')
    search_fields = ('category_name',)
    list_filter = ('is_active', 'created_date')
    ordering = ('-created_date',)
    
@admin.register(ComplianceCategory)
class ComplianceCategoryAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'community',
        'category_name',
        'created_date',
        'is_active',
    )
    search_fields = ('community__community_name', 'category_name__category_name')
    list_filter = ('is_active', 'created_date', 'community')
    ordering = ('-created_date',)
    raw_id_fields = ('community', 'category_name')


@admin.register(ComplianceComments)
class ComplianceCommentsAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user_type',
        'compliance_category',
        'community',
        'comment',
        'created_date',
        'is_active',
    )
    search_fields = (
        'user_type',
        'compliance_category__category_name__category_name',
        'community__name',
        'comment',
    )
    list_filter = ('user_type', 'is_active', 'created_date', 'community')
    ordering = ('-created_date',)
    raw_id_fields = ('compliance_category', 'community')


 
@admin.register(ScoringModel)
class ScoringModelAdmin(admin.ModelAdmin):
    list_display = ('title', 'community', 'model_type', 'is_applied')
    list_filter = ('model_type', 'is_applied', 'community')
    search_fields = ('title', 'description')
    ordering = ('community', 'title')

@admin.register(CategoryWeightage)
class CategoryWeightageAdmin(admin.ModelAdmin):
    list_display = ('scoring_model', 'category', 'weightage')
    list_filter = ('scoring_model', 'category')
    search_fields = ('scoring_model__title', 'category__name')
    ordering = ('scoring_model', 'category')

@admin.register(CategoriesRating)
class CategoriesRatingAdmin(admin.ModelAdmin):
    list_display = ('community', 'scoring_model')
    list_filter = ('community', 'scoring_model')
    search_fields = ('community__name', 'scoring_model__title')
    ordering = ('community', 'scoring_model')
 