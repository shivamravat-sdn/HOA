from django.contrib import admin

from authentication.models import OTP, AssignedCommunity, ClaimCommunityRequest, ClaimUploadedDocuments, EmailTemplate, ModuleRolePermissions, Modules, Roles, TempEmailCommunity, Users
# Register your models here.

class RolesAdmin(admin.ModelAdmin):
    list_display = ('role_name', 'is_super_admin')
    search_fields = ('role_name',)

class UsersAdmin(admin.ModelAdmin):
    list_display = ('email', 'first_name', 'last_name', 'role_id', 'is_active', 'is_staff')
    search_fields = ('email', 'first_name', 'last_name')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'role_id')
    ordering = ('email',)
    
class ClaimCommunityRequestAdmin(admin.ModelAdmin):
    list_display = ('claim_by_current_user_id', 'claim_for_community_id', 'claim_date', 'status', 'approved_date')
    list_filter = ('status', 'claim_date', 'approved_date')
    search_fields = ('claim_by_current_user_id__username', 'claim_for_community_id__name', 'status', 'description')
    ordering = ('-claim_date',)

class ClaimUploadedDocumentsAdmin(admin.ModelAdmin):
    list_display = ('claim_community_id', 'doc_name', 'doc_file')
    list_filter = ('claim_community_id',)
    search_fields = ('claim_community_id__claim_for_community_id__name', 'doc_name')
    ordering = ('claim_community_id',)
    
    
admin.site.register(Roles, RolesAdmin)
admin.site.register(Users, UsersAdmin)
admin.site.register(Modules)
admin.site.register(ModuleRolePermissions)
admin.site.register(ClaimCommunityRequest, ClaimCommunityRequestAdmin)
admin.site.register(ClaimUploadedDocuments, ClaimUploadedDocumentsAdmin)
admin.site.register(AssignedCommunity)
admin.site.register(TempEmailCommunity)

admin.site.register(OTP)

@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    list_display = ('name', 'subject', 'modified_date')
    search_fields = ('name', 'subject')