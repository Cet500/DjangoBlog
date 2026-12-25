"""Optional request-driven scheduler. A management command is also available."""

from .conf import configured


def _default():
    from .scheduler import timer

    return timer.maybe_publish_due


class ScheduledPublishMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response
        self.publish = configured("SCHEDULER") or _default()

    def __call__(self, request):
        self.publish(request=request)
        return self.get_response(request)
