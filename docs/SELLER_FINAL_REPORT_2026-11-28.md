# WHAT NOT? seller implementation handoff — 28 November 2026

The later owner attachment explicitly approved implementation and superseded the
earlier read-only audit. Work was performed sequentially in
`feature/seller-dashboard-20261128`, starting at
`3a79b6fceb18dfaab9f845b51e063a9fa3993999`. No commit, push, merge or deployment was
performed. Existing untracked files were preserved. This is a development
checkpoint, not a claim that the entire seller module is production ready.

## Requirement and phase status

“COMPLETE AND VERIFIED” below means focused automated behavior/contract tests
passed. It does not imply successful visual, device or production verification.

| Phase / requirement | Status | Implemented evidence and practical limits |
|---|---|---|
| 1: Dedicated seller routes and capability-aware sidebar/mobile navigation | COMPLETE AND VERIFIED | `src/components/SellerNavigation.ts`, `Shared.tsx`, `MobileNavigation.tsx`, `src/App.tsx`; focused navigation tests pass. Existing seller deep links retained. |
| 1: Minimal overview, hero/profile media, business name, verified status, true rating, statistics and quick actions; no graphs | IMPLEMENTED BUT UNVERIFIED | `src/pages/SellerWorkspace.tsx`; consumes actual summary/profile data. Browser appearance and responsive layout require manual checks. No fake verification or review fixtures enter normal application data. |
| 2: Persisted five-step registration, conditional categories, validation and save/resume | COMPLETE AND VERIFIED | `SellerBusinessProfile.tsx`, `SellerBusinessContext.tsx`, `backend/app/services/seller_business.py`; backend progress, persistence and ownership tests. Explicit completion retains existing listing capabilities; does not grant admin verification. Mobile completion still needs browser testing. |
| 3: Product CRUD, photos, price, stock, availability, categories, approval/resubmission | COMPLETE AND VERIFIED | Existing `SellerPages.tsx`, product services and image APIs reused; custom category description added. Delete archives records to preserve order history. Product image persistence/security regression tests pass. |
| 3: Unified service management, descriptions, prices, portfolios, categories and approval | COMPLETE AND VERIFIED | `SellerServices.tsx`, existing Creative/Professional APIs; domain-compatible category editing, legacy values preserved. Portfolio support uses existing HTTP/S links. Buyer service catalog UI retained. |
| 3 / original 14: Reported product image failure | PARTIAL | Existing isolated image upload/storage/capability tests pass; no reproducible universal upload defect was established. No speculative storage or authentication bypass applied. Browser reproduction of the reported user's precise failure remains necessary. |
| 4: Complete address, privacy, optional GST, hidden coordinates, profile/logo/hero upload/change/remove | COMPLETE AND VERIFIED | `SellerBusinessProfile.tsx`, `SellerBusinessMedia.tsx`, `business_media.py`; owned attachment normalization, replacement/removal and capability revocation covered by isolated persistence tests. Browser media display remains unverified. |
| 4: GST syntax/checksum, debounce/loading/retry, invalid/inactive/unavailable states and live-only green tick | COMPLETE AND VERIFIED | `SellerGst.tsx`, `utils/gstin.ts`, backend `gst.py`; focused frontend/backend tests. No format-only green verification. Changing GST clears prior eligibility. |
| 4: Genuine live GST registry connection | BLOCKED | Provider endpoint/credentials and vendor-specific integration acceptance are unavailable. Generic normalized HTTPS adapter and backend-only secret configuration are implemented; `TEST_ACTIVE` is restricted to test configuration and cannot grant genuine verification/nationwide access. |
| 4: Radius 1–50, quick choices, local/nationwide visibility with eligibility gates | COMPLETE AND VERIFIED | `SellerDelivery.tsx`, reach service, schema constraints and discovery change. Final onboarding and reach updates synchronize owned product radii and return affected approved listings to moderation. Genuine ACTIVE/LIVE verification must be fresh within seven days, with separate approved ownership and eligibility. Checkout shipping radius remains independently enforced. |
| 4: Ownership/eligibility operator workflow | PARTIAL | Admin-only API requires current GSTIN/check timestamp and an evidence reference, records an audit event. Dedicated admin review UI is not implemented. |
| 5: Orders, existing fulfillment/details, all-record weekly/monthly/yearly/lifetime counts | COMPLETE AND VERIFIED | `SellerOrderStats.tsx`, existing `OrderPages.tsx`, business summary; IST boundaries and more-than-100-order tests. Existing status transitions retained. Separate order group tabs are not added; counts distinguish active/delivered/cancelled. |
| 5: Bookings, requests, accept/decline/quotes, scheduling and availability | PARTIAL | Reuses private RFQs, quotes and accepted engagements. Working hours, open/closed days, blocked dates, copy-to-days, available 30-minute slots, booking list and cancellation implemented. Transactional locks prevent conflicting concurrent schedules. No new independent booking-request accept/decline lifecycle. No arbitrary partial-day block editor; cancelled engagement bookings cannot be rescheduled in place. |
| 6: Single Payments menu, Overview/History/Settings, accurate collections and zero commission | COMPLETE AND VERIFIED | `SellerPaymentOverview.tsx`, `SellerPaymentTabs.tsx`, `PaymentsPage.tsx`, `seller_financials.py`; decimal and existing payment regression tests. Old settings route retained. Confirmed seller-attested collections, pending and unrecorded amounts remain distinct; unsupported service collections are excluded. Cancelled-order confirmed collections are explicitly labelled gross, with no implied refund. |
| 6: Refund accounting | NOT STARTED | Explicitly labelled unsupported. No unsafe balance subtraction, payout, withdrawal or invented refund record. Existing COD preserved; real prepaid UPI stays disabled. |
| 7: Seller reviews page, average/count, product/service distinction | COMPLETE AND VERIFIED | `SellerReviews.tsx`, summary/reviews backend. Product reviews require authenticated buyer ownership of a COMPLETED transaction and actual ordered product; self reviews rejected; identical replay is idempotent. Existing eligible completed-service reviews reused. |
| 7: Buyer product review submission UI | NOT STARTED | Intentionally outside authorization. Secure submission endpoint exists; buyers need an approved UI change to submit through the app. List returns newest 100 reviews; aggregate count/average include all eligible reviews. |
| 8: Notifications, unread count, mark-as-read and destinations | COMPLETE AND VERIFIED | Existing recipient-scoped infrastructure and dedicated route retained; regression verification recorded below. |
| 8: Messages | PARTIAL | Dedicated page exposes existing participant-scoped service enquiries/quotes/engagement correspondence. General chat is not implemented or simulated. |
| 9: Additive schema/security compatibility | COMPLETE AND VERIFIED | New revisions 0016–0019 were applied only in generated isolated test schemas. Existing seller profiles, product/service categories, orders, payments and moderation records retained. Authorization and concurrent booking tests pass. |
| Original 14: Password recovery issue | BLOCKED | Existing recovery provider/configuration dependency remains. Email delivery was not enabled and no security bypass or historical email delivery was attempted. |
| 10: TypeScript and production build | COMPLETE AND VERIFIED | `tsc -b` and Vite production build pass. Build emits a >500 kB main bundle warning; no build error. |
| 10: Desktop/mobile localhost browser checks and screenshots | BLOCKED | Two fresh-profile headless Edge attempts failed to establish a stable debugging session/startup. No successful screenshot or visual verification is claimed. React DOM navigation tests are not substitutes for browser layout checks. |

## Routes and API integration

Dedicated seller pages: `/seller`, `/seller/products`, `/seller/services`,
`/seller/orders`, `/seller/bookings`, `/seller/payments`, `/seller/reviews`,
`/seller/availability`, `/seller/delivery`, `/seller/messages`,
`/seller/notifications`, `/seller/profile`.

Payments tabs use `?tab=overview`, `?tab=history`, `?tab=settings`; the default is
overview. Existing `/seller/payment-settings`, `/seller/creative`,
`/seller/professional`, product create/edit and order detail links remain routed.
`/seller#products` redirects to the dedicated product page. Existing shop location
tools remain available at `/seller/shop-location`.

New APIs, all prefixed `/api/v1`:

| Method | Endpoint | Purpose |
|---|---|---|
| GET / PUT | `/sellers/me/business` | Owned persisted business draft/profile |
| GET | `/sellers/me/business/summary?period=week\|month\|year\|lifetime` | All-record order and rating summary |
| GET | `/sellers/me/business/reviews` | Eligible completed product/service reviews |
| GET | `/sellers/me/business/financials` | Decimal product collection aggregates |
| GET / PUT | `/sellers/me/business/availability` | Hours, blocked dates and available slots |
| GET / POST | `/sellers/me/business/bookings` | Owned bookings / schedule accepted engagement |
| POST | `/sellers/me/business/bookings/{booking_id}/cancel` | Owned cancellation |
| PUT | `/sellers/me/business/reach` | Coverage and eligible visibility |
| POST | `/sellers/me/business/gst/verify` | Rate-limited registry adapter |
| POST | `/sellers/me/business/admin/{seller_user_id}/gst-review` | Admin-only documented ownership/eligibility decision |
| POST | `/sellers/me/business/media/{profile\|logo\|hero}` | Owned normalized media upload |
| POST | `/sellers/me/business/media/{slot}/remove` | Remove owned attachment/revoke current reference |
| GET | `/business-media/{owner}/{slot}/{key}?token=…` | Expiring owner/slot/key-bound image capability |
| POST | `/products/{product_id}/archive` | Archive owned product |
| POST | `/creative/listings/{listing_id}/archive` | Archive owned service |
| POST | `/orders/{order_id}/products/{product_id}/review` | Eligible buyer transaction review |

Product/service CRUD, product image handling, RFQs, quotes, engagements,
notifications, order fulfillment and COD/destination security reuse existing APIs.
New categories extend shared backend validation and discovery serialization;
buyer selectors and buyer service catalog presentation were not redesigned.

## Migrations and operational dependency

- `backend/alembic/versions/0016_seller_business.py`: user-owned business JSON state.
- `backend/alembic/versions/0017_seller_catalog.py`: additive custom descriptions,
  archival fields, expanded category constraints and product radius constraint.
- `backend/alembic/versions/0018_seller_availability.py`: availability and bookings.
- `backend/alembic/versions/0019_product_reviews.py`: unique transaction/product reviews.

Application readiness now expects 0019. The original application database remains
at 0015; it was not migrated. Updated code must not be demonstrated against that
database as though migration had occurred. Obtain a backup and separately authorize
application migration after reviewing this checkpoint. Downgrades deliberately do
not silently discard seller data; rollback needs an explicit restore/archive plan.

`scripts/seller_demo_server.py` provides an optional loopback-only synthetic demo in
a generated schema of the identity-checked designated test database. It disables
email, prepaid UPI and live GST, and cleans its generated schema on normal exit.
`scripts/seller_browser_check.mjs` is the attempted real-API browser harness; it
does not mock successful business responses. Neither script changes application
credentials or application database configuration.

## Verification evidence

- Guarded PostgreSQL `persistence_schema_runner.py --seller-checks`: **99 passed**,
  including new seller persistence/concurrency tests and existing product image,
  authorization, payments and Creative tests. This harness rejects the application
  database, checks test database identity and isolates writes to generated schemas.
- Backend focused unit/contracts: **118 passed** across seller business, catalog,
  GST, availability, financials, geography, product schema, onboarding and API contracts.
- Frontend seller/navigation/payment regression batch: **8 files, 55 tests passed**.
- TypeScript: `node node_modules/typescript/bin/tsc -b` exited 0.
- Production build: `node node_modules/vite/bin/vite.js build --config vite.config.ts`
  exited 0; 2,037 modules transformed. Main JS bundle approximately 632 kB before gzip.
- Additional backend upload/security/service/privacy/discovery checks: **87 passed**.
  Together with the first backend unit/contract batch: **205 passed**.
- Additional frontend product images, Creative workflows, order experience,
  notifications, wishlist, admin domain/access controls and payment behavior:
  **48 passed across 8 files**, after correcting stale history-tab expectations
  and limiting seller profile fetches to seller routes. The final targeted frontend
  batches total **103 passed across 16 files**. The admin/payment rerun used one
  worker to avoid contention; the existing five-second test limit was unchanged.
- Browser attempt metadata: ignored
  `docs/security/evidence/seller-2026-11-28/browser/results.json`; latest attempt
  records `Headless Edge startup unavailable`. **No successful screenshots.**
- Local demo API/frontend processes were stopped. Interruption left one owned
  synthetic schema; cleanup explicitly rechecked the designated database identity,
  generated schema format and the two exact synthetic accounts before removing it.
  Test-database public table counts were unchanged. The application database was
  not a cleanup target.

Intermediate failing tests were corrected rather than hidden: obsolete radius-4
rejection moved to 51; stale sidebar/category expectations updated; history tests
explicitly open the history tab; SQLite test mapping now permits the new user-ID
primary key; media capability security is documented in OpenAPI. A separate
read-only review found GST retriggering on unrelated profile saves, incompatible
service edit categories and onboarding radius synchronization. Regression tests
were added and all three issues corrected.

The broader compatibility checks also caught discovery fixtures without a database
session/custom-description field and a readiness fixture still pinned to 0015.
Local eligibility remains available without a session; nationwide eligibility
always requires persisted live evidence. Legacy mapper inputs tolerate an absent
custom description. Readiness acceptance is explicitly tested at 0019.

## Security and remaining risks

- Seller/admin RBAC and ownership checks remain on mutations. Product review writes
  derive the buyer from authentication. Media cannot attach another owner's key;
  removed current references no longer authorize delivery. Upload size/type/pixel
  normalization and private storage primitives are reused.
- Booking/availability mutations serialize on owned user/business rows; concurrent
  overlapping scheduling is covered by a real PostgreSQL test. Backend checks
  working hours, blocked dates, accepted engagement ownership and idempotency.
- GST credentials are SecretStr backend configuration; provider calls use HTTPS,
  bounded responses/timeouts, no redirects and sanitized unavailable errors.
  Live integration is unverified until an actual approved provider is available.
- Nationwide discovery requires genuine fresh registration plus ownership and
  eligibility approval. It does not bypass checkout delivery geography.
- Bulk reach changes deliberately reset affected approved product listings to
  pending approval; sellers should expect moderation after coverage changes.
- New JSON business state is validated by application schemas. Future independent
  writers must use the same validation rules; direct database writes are unsupported.
- Aggregate queries cover all eligible records but load rows in application memory;
  large-volume performance optimization and review pagination remain future work.
- Browser layout, stale/expired media UX, full onboarding under real GPS/permission
  conditions and deploy-time migration behavior require manual acceptance.
- No real GST verification, bank settlement, refund, new booking-request lifecycle
  or general chat completion is asserted. No AWS/database deployment was performed.

## Remaining work and demonstration plan

Tonight: review the diff and migrations; keep the application database unchanged.
Resolve any final focused test failures before a checkpoint. Prioritize only
verified defects; do not enable providers to make a demonstration appear complete.

Tomorrow, 29 November, 12:00–16:30 IST:

| Time | Work and acceptance gate |
|---|---|
| 12:00–12:30 | Start isolated synthetic demo, confirm correct schema/API, seller login, direct route refresh and capability navigation. |
| 12:30–13:15 | Desktop and mobile onboarding, address/GPS permissions, product/service CRUD, real uploads, archival and moderation. |
| 13:15–14:00 | Coverage boundaries, GST invalid/inactive/unavailable/test-only labels, payment history/settings, true rating summaries. Live GST only if credentials and provider acceptance are available. |
| 14:00–14:45 | Booking conflict/cancellation, order fulfillment/details, notifications and service correspondence; buyer/admin smoke checks. |
| 14:45–15:30 | Fix only verified demo blockers, rerun affected focused checks and build. |
| 15:30–16:00 | Freeze code, capture screenshots, rehearse synthetic demonstration and disclose unsupported workflows. |
| 16:00–16:30 | Buffer and client demonstration. |

Estimates after this checkpoint: manual desktop/mobile acceptance 2–3 hours;
provider-specific live GST integration 2–4 engineering hours after credentials plus
vendor turnaround; admin eligibility UI 2–4 hours; complete request/decline/reschedule
booking lifecycle 1–2 days; authorized buyer review UI 2–4 hours; participant-scoped
general chat 2–3 days; safe refund ledger/integration 2–4 days. These are scoped
estimates, not commitments to fit all remaining work before the demonstration.

The 4.5-hour testing window supports demonstrating the implemented subset only if
manual acceptance passes. Full module completion before the deadline is not
credible with the external and remaining workflow dependencies above.

## Exact changed-file manifest and final checks

The manifest below is generated from Git working-tree paths, excluding the 24
preexisting untracked files. New files are intentionally untracked until reviewed;
nothing was staged. Ignored build/browser/test artifacts are not source changes.


```text
 M backend/app/api/routes/creative.py
 M backend/app/api/routes/orders.py
 M backend/app/api/routes/products.py
 M backend/app/core/config.py
 M backend/app/db/schema.py
 M backend/app/main.py
 M backend/app/models/__init__.py
 M backend/app/models/creative.py
 M backend/app/models/product.py
 M backend/app/repositories/products.py
 M backend/app/schemas/creative.py
 M backend/app/schemas/product.py
 M backend/app/services/abuse.py
 M backend/app/services/creative.py
 M backend/app/services/discovery.py
 M backend/app/services/geography.py
 M backend/app/services/mappers.py
 M backend/app/services/products.py
 M backend/app/services/wishlist.py
 M backend/persistence_schema_runner.py
 M backend/tests/persistence/test_authorization.py
 M backend/tests/test_api_contracts.py
 M backend/tests/test_geography.py
 M backend/tests/test_product_schemas.py
 M backend/tests/test_public_discovery.py
 M backend/tests/test_seller_onboarding_flow.py
 M src/App.tsx
 M src/BusinessScope.test.tsx
 M src/api/creative.ts
 M src/api/discovery.ts
 M src/api/products.ts
 M src/api/types.ts
 M src/components/MobileNavigation.test.tsx
 M src/components/MobileNavigation.tsx
 M src/components/Shared.tsx
 M src/components/Sidebar.test.tsx
 M src/pages/CreativePages.tsx
 M src/pages/OrderPages.tsx
 M src/pages/PaymentSettingsPages.tsx
 M src/pages/PaymentsPage.test.tsx
 M src/pages/PaymentsPage.tsx
 M src/pages/SellerPages.tsx
 M src/pages/SellerPayments.test.tsx
 M src/types.ts
 M src/utils/validation.ts
?? backend/alembic/versions/0016_seller_business.py
?? backend/alembic/versions/0017_seller_catalog.py
?? backend/alembic/versions/0018_seller_availability.py
?? backend/alembic/versions/0019_product_reviews.py
?? backend/app/api/routes/business_media.py
?? backend/app/api/routes/seller_business.py
?? backend/app/models/product_review.py
?? backend/app/models/seller_booking.py
?? backend/app/models/seller_business.py
?? backend/app/schemas/seller_availability.py
?? backend/app/schemas/seller_business.py
?? backend/app/services/business_media.py
?? backend/app/services/gst.py
?? backend/app/services/product_reviews.py
?? backend/app/services/seller_availability.py
?? backend/app/services/seller_business.py
?? backend/app/services/seller_financials.py
?? backend/tests/persistence/test_seller_module.py
?? backend/tests/test_gst_verification.py
?? backend/tests/test_seller_availability.py
?? backend/tests/test_seller_business.py
?? backend/tests/test_seller_catalog.py
?? backend/tests/test_seller_financials.py
?? docs/SELLER_FINAL_REPORT_2026-11-28.md
?? docs/SELLER_IMPLEMENTATION_2026-11-28.md
?? scripts/seller_browser_check.mjs
?? scripts/seller_demo_server.py
?? src/api/sellerBusiness.ts
?? src/components/SellerBusinessMedia.tsx
?? src/components/SellerGst.tsx
?? src/components/SellerNavigation.test.ts
?? src/components/SellerNavigation.ts
?? src/components/SellerOrderStats.tsx
?? src/components/SellerPaymentOverview.tsx
?? src/components/SellerPaymentTabs.tsx
?? src/pages/SellerAvailability.tsx
?? src/pages/SellerBusinessProfile.tsx
?? src/pages/SellerDelivery.tsx
?? src/pages/SellerModule.test.tsx
?? src/pages/SellerReviews.tsx
?? src/pages/SellerServices.tsx
?? src/pages/SellerWorkspace.tsx
?? src/state/SellerBusinessContext.tsx
?? src/styles/seller-workspace.css
?? src/utils/gstin.test.ts
?? src/utils/gstin.ts
?? src/utils/serviceCategories.test.ts
?? src/utils/serviceCategories.ts
```

Final source status: 45 tracked files modified; 48 new source/report/harness files untracked; 24 original untracked files still untracked. Nothing staged; HEAD remains 3a79b6f. Git diff --check passes (line-ending normalization warnings only).

Tracked-file diff summary: **45 files changed, 185 insertions, 78 deletions**.
Git's tracked diff excludes the 48 new files listed above. Temporary editing,
manifest and cleanup helpers created during implementation were removed; the
reusable isolated demo/browser harnesses remain for review.
