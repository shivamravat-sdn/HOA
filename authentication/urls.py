from django.urls import path

from authentication.views.emailviews import varification_mail
from .views.authviews import (RegisterUser, LoginUser, ForgotPasswordView, 
                              ForgotPasswordOtpView, ResetPasswordView, RolesListView, UserManagementAPIView, 
                              VerifyEmailOtpView, UserView, SuperUserLogin,
                              VerifyOTPAPIView,ResendOTPView,UserProfileView)


urlpatterns = [
  
    path('register/', RegisterUser.as_view(), name='register'),
    path('getroles/', RolesListView.as_view(), name='getroles'),
    
    path('login/', LoginUser.as_view(), name='login'),
    path('superuserlogin/', SuperUserLogin.as_view(), name='login'),
    
    path('verify-otp/', VerifyOTPAPIView.as_view(), name='verify-otp'),
    path('resend-otp/', ResendOTPView.as_view(), name='resend-otp'),
    
    path('<int:id>/', UserView.as_view(), name='userview'),
    
    path('forgotpassword/', ForgotPasswordView.as_view(), name='forgotpassword'),
    path('resetpassword/', ResetPasswordView.as_view(), name='resetpassword'),
    
    
    path('user_management/', UserManagementAPIView.as_view(), name='usermanagement'),
    
    
    
    path('verifyemail-otp/', VerifyEmailOtpView.as_view(), name='verifyemail-otp'),
    path('forgotpassword-otp/', ForgotPasswordOtpView.as_view(), name='forgotpasswordotp'),
    
    path('webcard/<str:realtor_code>',UserProfileView.as_view(),name='profile-link'),
    

    
    path('email/', varification_mail, name='email'),
]
