from django.utils.deprecation import MiddlewareMixin
from django.utils.timezone import now
from .models import VisitorTrack

class VisitorTrackingMiddleware(MiddlewareMixin):
    def process_request(self, request):
        ip = self.get_client_ip(request)

        # Check if IP already exists in database
        visitor, created = VisitorTrack.objects.get_or_create(ip_address=ip)

        if not created:
            # VisitorTrack.visit_count += 1
            visitor.last_visit = now()
            visitor.save()

    def get_client_ip(self, request):
        """Retrieve the IP address of the visitor."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip
