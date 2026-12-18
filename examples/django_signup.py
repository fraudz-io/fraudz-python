"""Django: score a sign-up form, fail open if Fraudz can't be reached, and keep the lead id for later."""

from django.http import HttpRequest, HttpResponse

import fraudz

client = fraudz.Fraudz()  # FRAUDZ_SECRET_KEY in the environment; one client for the whole app


def signup(request: HttpRequest) -> HttpResponse:
    email = request.POST["email"]
    try:
        result = client.check_lead(
            email=email,
            session_id=request.POST.get("fraudz_session"),  # hidden field filled with Fraudz.sessionId()
            ip=request.META.get("REMOTE_ADDR"),
            user_agent=request.META.get("HTTP_USER_AGENT"),
        )
    except fraudz.APIConnectionError:
        result = None  # never lose a real customer because of a network problem

    if result and result.blocked:
        return HttpResponse("We couldn't create your account. Contact support if this is a mistake.", status=400)
    # ... create the account, storing result.lead_id to report the outcome later:
    #     client.report_outcome(lead_id, "genuine")  once the customer pays or sales qualifies them
    return HttpResponse("Welcome!")
