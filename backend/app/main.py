from contextlib import asynccontextmanager
from threading import Lock

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import mfa_auth, admin, auth, health, orders, products, addresses, sellers, discovery
from app.api.routes import notifications, properties, creative, product_images, payments, checkout, wishlist
from app.api.routes import seller_business, business_media, seller_documents
from app.api.errors import install_error_handlers
from app.core.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(application):
        try:
            yield
        finally:
            if application.state.database_engine is not None:
                application.state.database_engine.dispose()
                application.state.database_engine = None

    application = FastAPI(
        title="What Not? API", version="0.1.0",
        description="Controlled-beta marketplace: Homemade orders, sale properties and Creative Services. Locality discovery; exact delivery eligibility at checkout. Direct COD/UPI records only; the platform does not process payments.",
        lifespan=lifespan,
        docs_url=None if settings.environment == 'production' else '/docs',
        redoc_url=None if settings.environment == 'production' else '/redoc',
        openapi_url=None if settings.environment == 'production' else '/openapi.json',
    )
    application.state.settings = settings
    application.state.database_engine = None
    application.state.database_engine_lock = Lock()
    install_error_handlers(application)

    @application.middleware('http')
    async def private_api_cache_policy(request, call_next):
        from app.services.beta_policy import marketplace_route_blocked
        if marketplace_route_blocked(request.app.state.settings, request.method, request.url.path):
            response = JSONResponse({'detail': 'Marketplace access is disabled during the seller beta'}, status_code=403)
        else:
            response = await call_next(request)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    application.add_middleware(
        CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "Idempotency-Key", "X-WhatNot-CSRF", "X-Document-Filename"],
    )
    if settings.trusted_hosts:
        application.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts,
                                   www_redirect=False)
    for router in (health.router, auth.router, mfa_auth.router, products.router, orders.router, admin.router, addresses.router, sellers.router, discovery.router, notifications.router, properties.router, creative.router, product_images.router, payments.router, checkout.router, wishlist.router, seller_business.router, business_media.router, seller_documents.router):
        application.include_router(router, prefix="/api/v1")
    return application


app = create_app()
