"""One environment policy for registration, sessions and marketplace ingress.

Business approval is a separate database policy. Neither policy trusts UI roles.
"""
import re
from fastapi import HTTPException


def require_identity(settings, email, role, *, registration=False):
    if settings.seller_only_beta_enabled:
        sellers = settings.beta_allowed_emails
        admins = settings.seller_beta_admin_emails
        allowed = bool(sellers) and (
            role == 'SELLER' and email.lower() in sellers or
            role == 'ADMIN' and not registration and email.lower() in admins)
        if not allowed:
            raise HTTPException(403, 'This identity is not admitted to the seller beta')
        return
    from app.services.abuse import require_beta_admission
    require_beta_admission(settings, email)


def marketplace_route_blocked(settings, method, path):
    if not settings.seller_only_beta_enabled:
        return False
    if re.match(r'^/api/v1/(?:discovery|checkout|wishlist)(?:/|$)', path):
        return True
    if method in {'GET', 'HEAD'}:
        return (path.rstrip('/') == '/api/v1/creative/listings' or
                path.rstrip('/') == '/api/v1/properties' or
                bool(re.fullmatch(r'/api/v1/properties/[0-9]+/?', path)) or
                bool(re.fullmatch(r'/api/v1/products(?:/[0-9]+)?/?', path)))
    return False


def require_new_transactions(settings):
    if settings is not None and settings.seller_only_beta_enabled:
        raise HTTPException(403, 'New buyer transactions are disabled during the seller beta')
