"""Optional request-driven scheduler. A management command is also available."""

from .conf import configured
from .registration import publication_timer


class ScheduledPublishMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.publish = configured("SCHEDULER") or publication_timer().maybe_publish_due

    def __call__(self, request):
        self.publish(request=request)
        return self.get_response(request)
