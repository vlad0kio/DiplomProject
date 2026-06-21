class GuestTokenMiddleware:
    """Выдаёт гостю постоянный cookie-токен для сохранения переписок между визитами."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.user.is_authenticated:
            from .guest_utils import get_guest_token

            get_guest_token(request)

        response = self.get_response(request)

        if not request.user.is_authenticated:
            from .guest_utils import apply_guest_token_cookie

            response = apply_guest_token_cookie(request, response)

        return response
