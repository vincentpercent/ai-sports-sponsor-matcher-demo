from .models import CompanyProfile

def render_mailto(profile: CompanyProfile) -> str:
    """
    Собирает mailto-ссылку из темы и тела письма.
    """
    to = profile.company.manager.email or ""
    sub = (profile.offer_email_subject or "").replace(" ", "%20")
    body = (profile.offer_email_body or "").replace("\n", "%0D%0A")
    return f"mailto:{to}?subject={sub}&body={body}"
