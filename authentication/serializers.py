from rest_framework import serializers

from community.models import SubVendorType
from .models import Users, Roles, OTP, AssignedCommunity, TempEmailCommunity
from django.contrib.auth.hashers import make_password
from HOA_Verified import utils
import random
import string


class UserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    sub_vendor_type = serializers.SerializerMethodField()
    vendor = serializers.SerializerMethodField()

    class Meta:
        model = Users
        fields = ['id', 'first_name', 'last_name', 'email', 'password', 'phone_number', 'address', 'bldg_suite_unit',
                  'zipcode', 'city', 'state', 'realestate_lic_no', 'state_lic_issued', 'brokerage_number',
                  'property_management_company_name', 'created_date', 'modified_date', 'community_id', 'role_id',
                  'role', 'image', 'is_active', 'is_super_subscribed', 'is_trial_activated', 'trial_started_at',
                  'trial_ends_at', 'trial_community', 'brokerage_name', 'real_estate_website_url', 'brokerage_logo',
                  'realtor_code', 'about_me_url', 'facebook_profile_url','instagram_profile_url','youtube_profile_url','sub_vendor','sub_vendor_type','tiktok_profile_url','linkedin_profile_url','twitter_profile_url','vendor','business_category_id']
        extra_kwargs = {'password': {'write_only': True}}  # Make password write-only

    def get_role(self, obj):
        """Retrieve the role name based on the role_id."""
        return obj.role_id.role_name if obj.role_id else None
    
    def get_sub_vendor_type(self, obj):
        if obj.role_id and obj.role_id.role_name == "Vendor": 
            return obj.sub_vendor.sub_vendor_type if obj.sub_vendor else None 
        return None  
    
    def get_vendor(self, obj):
        if obj.role_id and obj.role_id.role_name == "Vendor":
            if obj.sub_vendor and obj.sub_vendor.vendor:
                return obj.sub_vendor.vendor.vendor  
        return None

    def validate(self, data):
        """
        Custom validation to:
        - Ensure realtors provide brokerage-related fields.
        - Prevent other users from submitting brokerage-related fields.
        """
        role = data.get('role_id', self.instance.role_id if self.instance else None)
        is_realtor = role and role.role_name.lower() == 'realtor'
        is_vendor = role and role.role_name.lower() == 'vendor'

        realtor_required_fields = ['brokerage_name', 'real_estate_website_url', 'brokerage_logo']
        vendor_allowed_fields = ['brokerage_name','real_estate_website_url', 'sub_vendor']

        if not self.instance:
            if is_realtor:
                missing_fields = [field for field in realtor_required_fields if not data.get(field)]
                if missing_fields:
                    raise serializers.ValidationError(
                        {field: "This field is required for realtors." for field in missing_fields}
                    )
            elif is_vendor:
                # Check if any extra fields were submitted other than the allowed ones
                extra_fields = [field for field in data.keys() if field in realtor_required_fields and field not in vendor_allowed_fields]
                if extra_fields:
                    raise serializers.ValidationError(
                        {field: "This field is only allowed for realtors." for field in extra_fields}
                    )
                # Ensure both vendor fields are provided
                for field in vendor_allowed_fields:
                    if not data.get(field):
                        raise serializers.ValidationError({
                            field: "This field is required for vendors."
                        })
            else:
                # For all other roles, reject any realtor/vendor-specific fields
                all_restricted_fields = set(realtor_required_fields + vendor_allowed_fields)
                disallowed_fields = [field for field in data.keys() if field in all_restricted_fields]
                if disallowed_fields:
                    raise serializers.ValidationError(
                        {field: "This field is not allowed for your role." for field in disallowed_fields}
                    )

        return data

    def generate_unique_realtor_code(self, first_name):
        """
        Generates a unique realtor code using the user's first name + a random number.
        Ensures the code is not already in use.
        """
        base_name = first_name.lower()
        while True:
            random_number = ''.join(random.choices(string.digits, k=3))
            realtor_code = f"{base_name}{random_number}"
            
            # Check if realtor code is unique and not already in use
            if not Users.objects.filter(realtor_code=realtor_code).exists():
                return realtor_code 

    def create(self, validated_data):
        validated_data['email'] = validated_data['email'].lower()

        if Users.objects.filter(email=validated_data['email']).exists():
            raise serializers.ValidationError({'email': 'A user with this email already exists.'})

        # Hash the password before saving
        password = validated_data.pop('password')

        # Generate a unique realtor code & ensure realtor fields are set
        role = validated_data.get('role_id')
        is_realtor = role and role.role_name.lower() == 'realtor'
        is_vendor = role and role.role_name.lower() == 'vendor'

        # Remove user-submitted sub_vendor to prevent misuse
        user_supplied_sub_vendor = validated_data.pop('sub_vendor', None)

        if is_realtor:
            first_name = validated_data.get('first_name', 'realtor')
            validated_data['realtor_code'] = self.generate_unique_realtor_code(first_name)
            try:
                sub_vendor_instance = SubVendorType.objects.get(sub_vendor_type__iexact="real estate services")
                validated_data['sub_vendor'] = sub_vendor_instance
            except SubVendorType.DoesNotExist:
                raise serializers.ValidationError({'sub_vendor': "'real estate services' SubVendorType does not exist."})

        elif is_vendor:
            if not user_supplied_sub_vendor:
                raise serializers.ValidationError({'sub_vendor': 'This field is required for vendors.'})
            validated_data['sub_vendor'] = user_supplied_sub_vendor

            parent = user_supplied_sub_vendor.parents
            if parent:
                validated_data['business_category_id'] = parent.id
            else:
                validated_data['business_category_id'] = None

            # Vendors are not allowed to submit realtor-specific fields
            for field in ['brokerage_logo']:
                if field in validated_data:
                    raise serializers.ValidationError({
                        field: "This field is only allowed for realtors."
                    })

        elif user_supplied_sub_vendor:
            raise serializers.ValidationError({
                'sub_vendor': "This field is only allowed for vendors or assigned internally for realtors."
            })


        user = Users.objects.create(**validated_data)
        user.set_password(password)
        user.is_active = True
        user.save()
        
        temp_email_objs = TempEmailCommunity.objects.filter(email=user.email, is_assigned=False)
        if temp_email_objs.exists():
            assigned_communities = [
                AssignedCommunity(community=temp_email_obj.community, user=user) for temp_email_obj in temp_email_objs
            ]
            for temp_email_obj in temp_email_objs:
                temp_email_obj.is_assigned = True
                temp_email_obj.assigned_user = user
                temp_email_obj.save()
                
            AssignedCommunity.objects.bulk_create(assigned_communities)
        
        #Sent validation email with OTP
        # otp_instance, validity_minutes = OTP.generate_otp(user, 'email_verification')
        # template_name = "EMAIL_VERIFICATION_OTP"
        # context_data = {
        #     'first_name': user.first_name,
        #     'last_name': user.last_name,
        #     'otp': otp_instance.otp,
        #     'validity': validity_minutes,
        # }
        # utils.send_html_email(to_email=user.email, template_name=template_name, context_data=context_data)
        
        return user

    def update(self, instance, validated_data):
        # Standard fields for all users
        instance.first_name = validated_data.get('first_name', instance.first_name)
        instance.last_name = validated_data.get('last_name', instance.last_name)
        instance.phone_number = validated_data.get('phone_number', instance.phone_number)
        instance.address = validated_data.get('address', instance.address)
        instance.state = validated_data.get('state', instance.state)
        instance.city = validated_data.get('city', instance.city)
        instance.zipcode = validated_data.get('zipcode', instance.zipcode)

        # Handle realtor-specific fields
        role = validated_data.get('role_id', instance.role_id)
        if role and role.role_name.lower() == 'realtor':
            # Only update these fields if the user is a realtor
            instance.brokerage_name = validated_data.get('brokerage_name', instance.brokerage_name)
            instance.real_estate_website_url = validated_data.get('real_estate_website_url', instance.real_estate_website_url)
            instance.about_me_url = validated_data.get('about_me_url', instance.about_me_url)
            
            # Social media fields (optional)
            instance.facebook_profile_url = validated_data.get('facebook_profile_url', instance.facebook_profile_url)
            instance.instagram_profile_url = validated_data.get('instagram_profile_url', instance.instagram_profile_url)
            instance.youtube_profile_url = validated_data.get('youtube_profile_url', instance.youtube_profile_url)
            instance.tiktok_profile_url = validated_data.get('tiktok_profile_url', instance.tiktok_profile_url)
            instance.linkedin_profile_url = validated_data.get('linkedin_profile_url', instance.linkedin_profile_url)
            instance.twitter_profile_url = validated_data.get('twitter_profile_url', instance.twitter_profile_url)

            # Handle brokerage_logo (optional during update)
            brokerage_logo = validated_data.get('brokerage_logo', instance.brokerage_logo)
            if brokerage_logo is not None:  # Only update if provided
                instance.brokerage_logo = brokerage_logo

        # Handle profile image update (optional)
        profile_image = validated_data.get('image', instance.image)
        if profile_image is not None:  # Only update if provided
            instance.image = profile_image

        if role and role.role_name.lower() == 'vendor':
            instance.brokerage_name = validated_data.get('brokerage_name', instance.brokerage_name)
            instance.sub_vendor = validated_data.get('sub_vendor', instance.sub_vendor)

        # Save the instance after making updates
        instance.save()
        return instance

    
class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ForgotPasswordOtpSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.IntegerField()

class ResetPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    new_password = serializers.CharField()

class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = Roles
        fields = ['id', 'role_name']
        
class TempEmailSerializer(serializers.ModelSerializer):
    class Meta:
        model = TempEmailCommunity
        fields = "__all__"        

