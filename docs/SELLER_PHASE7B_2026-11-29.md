# WHAT NOT? - Phase 7B seller access control and approval enforcement

Date: 29 November 2026. Scope stops at Phase 7B. Production target: 1 January 2027.

## 1. Starting and final repository state

Branch remains `feature/seller-dashboard-20261128`; HEAD remains `0760434b9d0afa560325ffa830f6af7356979982`.
Starting local schema was `0020`; final local schema is `0021` on the existing loopback `whatnot_app_dev` database.
All 34 original untracked files have identical SHA-256 hashes to the pre-edit baseline.
Existing committed seller UI/history were preserved. No commit, push, historical migration rewrite, dependency installation, AWS access, live EC2 change or production DB action occurred.
The original Phase 7A chat audit and Phase 1-4/local readiness/payment reports informed this work. The detailed Phase 7B attachment served as the implementation specification.

## 2. Implemented requirements

- Central environment-controlled seller admission uses `SELLER_ONLY_BETA_ENABLED`, existing `BETA_ALLOWED_EMAILS` for invited sellers, and separate `SELLER_BETA_ADMIN_EMAILS` for existing operators. A missing seller invitation list fails startup; overlapping seller/operator invitations fail startup. Database roles determine authorization.
- Registration, login, current-session authorization and refresh enforce the same identity policy. A previously issued buyer token cannot bypass a mode change; denied refresh revokes its session family and clears its cookie. Existing buyer records are preserved.
- Middleware blocks marketplace discovery/product/public property/service browse routes before storage access. Checkout and new orders have additional domain guards. Buyer-only enquiries, acceptance and new visits cannot authenticate in this mode. Seller-owned history and authorized admin reads remain available.
- Prepaid UPI remains unavailable; enabling it or live GST with seller-only mode fails configuration validation. Actual email/GST/UPI configuration was not enabled or changed.
- Business review has persistent DRAFT/PENDING_REVIEW/APPROVED/REJECTED/SUSPENDED states, versioned changes, reasons, reviewer/timestamps and append-only audit events. Business approval does not grant identity, GST, account activation or listing verification.
- Shared business approval gates protect products, services, properties, discovery, wishlist, checkout and new orders. Unapproved sellers can edit their own profile, upload permitted business photos, prepare listings and correct/resubmit rejection.
- Material profile, legacy shop, dispatch, reach and photo edits invalidate approval and stale review versions. Suspension cannot be cleared by a seller save. Nationwide selling still requires the independent fresh LIVE GST/ownership/eligibility policy.
- Minimal admin pending retrieval and review contracts exist. All business-review HTTP mutations and manual GST-review mutations remain disabled because verified application MFA is unavailable. No header, request flag or environment bypass exists. Domain approval tests construct synthetic authority only inside isolated test schemas.
- Existing accepted work remains deliverable. Pre-0021 orders receive a policy marker preserving legacy acceptance/fulfilment; future orders default to requiring business approval. Existing property enquiries can be answered and visits rejected/cancelled after business suspension. Public property detail reads no longer take row locks.
- Seller UI adds status/reason/correction information, disables unapproved product reactivation and new quotation submission, and keeps seller-only return navigation in the seller workspace. No dashboard redesign or unrelated buyer/admin UI was introduced.
- Nginx repository template allows 5 MiB only on the three raw-byte business photo upload routes. These routes do not use multipart, so multipart overhead is zero. Global 256 KiB remains; backend normalization/size validation, security headers and rate limits remain. No live Nginx change occurred.

## 3. Changed files

The following list distinguishes this phase's files from the 34 pre-existing untracked files. Generated test evidence, build output, local process logs and backups are not source changes.

- `backend/.env.example`
- `backend/alembic/versions/0021_business_review.py`
- `backend/app/api/dependencies.py`
- `backend/app/api/routes/admin.py`
- `backend/app/api/routes/auth.py`
- `backend/app/api/routes/properties.py`
- `backend/app/api/routes/seller_business.py`
- `backend/app/core/config.py`
- `backend/app/db/schema.py`
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/models/business_review.py`
- `backend/app/models/order.py`
- `backend/app/models/seller_business.py`
- `backend/app/repositories/products.py`
- `backend/app/services/beta_policy.py`
- `backend/app/services/business_media.py`
- `backend/app/services/business_review.py`
- `backend/app/services/checkout.py`
- `backend/app/services/creative.py`
- `backend/app/services/moderation.py`
- `backend/app/services/orders.py`
- `backend/app/services/payment_settings.py`
- `backend/app/services/products.py`
- `backend/app/services/properties.py`
- `backend/app/services/seller_business.py`
- `backend/app/services/sellers.py`
- `backend/app/services/wishlist.py`
- `backend/persistence_schema_runner.py`
- `backend/tests/persistence/synthetic_business_review.py`
- `backend/tests/persistence/test_authorization.py`
- `backend/tests/persistence/test_creative.py`
- `backend/tests/persistence/test_properties.py`
- `backend/tests/persistence/test_seller_module.py`
- `backend/tests/persistence/test_seller_phase7b.py`
- `backend/tests/persistence/test_seller_phase7b_migration.py`
- `backend/tests/persistence/test_services_marketplace.py`
- `backend/tests/test_seller_beta_policy.py`
- `backend/tests/test_seller_business.py`
- `deploy/nginx/whatnot.conf.template`
- `docs/SELLER_PHASE7B_2026-11-29.md`
- `docs/superpowers/plans/2026-11-29-seller-phase7b.md`
- `scripts/seller_local_server.py`
- `scripts/seller_phase7b_database.py`
- `src/api/sellerBusiness.ts`
- `src/components/SellerApprovalNotice.test.tsx`
- `src/components/SellerApprovalNotice.tsx`
- `src/components/SellerSetupChecklist.tsx`
- `src/components/Shared.tsx`
- `src/pages/CreativePages.tsx`
- `src/pages/SellerBusinessProfile.tsx`
- `src/pages/SellerPages.tsx`
- `src/pages/SellerRefinement.test.tsx`
- `src/pages/SellerServices.tsx`

## 4. Authorization policy matrix

| Actor / operation | Seller-only beta ON | Mode OFF |
|---|---|---|
| Invited SELLER registration/login/current session | Allowed for matching stored SELLER role; ordinary ownership checks still apply | Existing registration/admission policy |
| Uninvited seller or BUYER, including old access/refresh session | Denied; no account deletion or role rewrite | Existing admission/RBAC/session policy |
| Existing ADMIN on separate operator list | Authorized admin reads retained; cannot register an admin | Existing admin policy |
| Seller using buyer role or another seller's record | Denied | Existing RBAC/ownership checks |
| Public marketplace/discovery, checkout and new orders | Denied, including admitted seller/admin requests to blocked marketplace paths | Existing policy plus business approval gates |
| New buyer enquiries/bookings/acceptance | Denied by current-role admission and Buyer dependency | Requires existing buyer ownership/listing/business eligibility |
| Seller draft/profile/photo preparation | Allowed for admitted owner regardless of business approval | Same business preparation policy |
| Publication/new commercial acceptance | Business approval required; live buyer transactions additionally disabled | Business approval plus independent listing/transaction rules |
| Historical seller fulfilment/resolution/history | Allowed within existing owner/status permissions | Same |
| Business/GST privileged review mutation | Disabled: ordinary admin authentication is insufficient; 503 after admin check | Also disabled pending verified MFA |
| PAN/Aadhaar/sensitive identity collection | Disabled | Disabled |

Mode OFF preserves the original admission and marketplace access policy; the explicitly requested business approval requirement applies in both modes. It does not restore publication for pending businesses. Role changes are never accepted from navigation or request data.

## 5. Business state transitions

| Current state | Action | Result / constraints |
|---|---|---|
| No business / DRAFT | Save draft | DRAFT; material edits increment audit version |
| DRAFT | Submit valid onboarding | PENDING_REVIEW; no auto-approval |
| REJECTED | Correct and resubmit | PENDING_REVIEW; clears prior decision metadata; auditable version |
| PENDING_REVIEW | Authorized approve / reject | APPROVED / REJECTED; reject requires reason |
| DRAFT/PENDING_REVIEW/APPROVED/REJECTED | Authorized suspend | SUSPENDED; reason required |
| SUSPENDED | Authorized reinstate | APPROVED; reason and fresh verified authority required |
| APPROVED | Material business/photo/dispatch/reach edit | PENDING_REVIEW; stale expected versions rejected |
| SUSPENDED | Seller save/resubmit | Remains SUSPENDED; no self-reinstatement |

Every privileged decision requires active ADMIN and SELLER rows, no self-review, current integer expected version, allowed transition, fresh server authority and transactional locks. The domain supports these transitions, but HTTP cannot obtain authority until Phase 7C implements real verified MFA. CHECK/FK/unique constraints reject invalid states, missing decision authority, invalid reasons, self-review and duplicate business versions. Transition sequencing additionally lives in the service; it is not claimed as a complete database state machine. PostgreSQL audit triggers reject UPDATE, DELETE and TRUNCATE; a database owner can still alter/drop database objects, so this is not tamper-proof against a privileged DBA.

## 6. Migration and backup evidence

New sequential migration: `backend/alembic/versions/0021_business_review.py`, parent `0020`.
It adds business review columns, constraints/event table and audit triggers. Existing submitted profiles become PENDING_REVIEW and other profiles DRAFT; no seller becomes APPROVED and no historical event is fabricated.
The additive `orders.business_approval_required` column is false for existing rows and defaults true for future rows. Existing order columns/statuses/items remain unchanged. Downgrade refuses destructive review-history loss; recovery requires a reviewed restore.

Final backup directory (outside Git): `C:/Users/DELL/WhatNot-Local-Backups/seller-phase7b-20261129T074836Z/`.
Archive: `whatnot_app_dev_before_0021.dump`; verification ledger: `verification.json`.

- Backup SHA-256: `f0ddea38fa3226cc5532479e1c9c7a8622df4ed45888f4358eda70fef5617265`.
- Migration SHA-256: `8d60468b851e41f3ce014ecb1a8b887195d415f5f7550cb921604967a89a54af`.
- `pg_dump` custom archive checksum and `pg_restore --list` passed. A real full restore was performed into an owned temporary PostgreSQL cluster on a different loopback port, followed by 0020-to-0021 migration and preservation comparisons. Temporary cluster was cleaned up.
- The final rehearsal and final local apply each exited 0 through a Python subprocess wrapper that captured native exit status.
- Local apply required no application servers on 8000/5173, exact local DB identity, matching backup/migration hashes, unchanged original fingerprints/sequences and ACCESS EXCLUSIVE locks on all original tables. Alembic used one outer transaction; before/after comparisons passed before commit.
- All original columns across 35 application tables and every original sequence value were preserved. Counts include 12 users, 5 seller profiles, 2 business profiles, 7 products, 1 creative listing, 5 orders and 5 order items. All five old orders have the legacy marker; zero businesses were auto-approved; review events start empty. Post-server-start read-only checks also preserved fingerprints/sequences.
- An initial apply safety assertion stopped before migration because UTC backup timestamp strings were compared against an Asia/Calcutta connection. Read-only checks proved unchanged 0020 data; using the same UTC connection setting corrected the comparison. No comparison was removed or weakened.

## 7. Focused verification results

| Check | Final observed result | Evidence under ignored `.superpowers/phase7b/` |
|---|---|---|
| Phase 7B PostgreSQL security/lifecycle/migration/concurrency | 30 passed, 49.72 s | `review-final.log` |
| Backend admission/business/GST/auth/session focused tests | 82 passed, 31.21 s | `backend-final.log` |
| Existing seller/product-image/authorization/payment/creative compatibility | 98 passed, 1 failed in final batch; the single fixture corrected and rerun passed (98 deselected) | `persistence-final.log`, `persistence-final-correction.log` |
| Property moderation/privacy/history/independent races | 14 passed, 40.59 s | `property-final.log` |
| Seven focused frontend files | 51 passed, 70.40 s | `frontend-final.log` |
| TypeScript `tsc -b` after final UI edits | Exit 0 | `typescript-final.log` |
| Single stable Vite production build | 2048 modules transformed; bundle written; built in 9.06 s; >500 kB chunk warning | `build-final.log`, `dist/` |
| Patch whitespace / original untracked integrity | `git diff --check` exit 0; 34/34 original hashes unchanged | baseline and final checks |

There are 276 distinct passing focused test cases across the final selections (82 + 30 + 99 including corrected rerun + 14 + 51). The 99-case compatibility result is an aggregate of 98 passing final-batch tests and one passing targeted rerun, not a claim of a second all-green 99-case rerun. No full regression suite was run.
The production build completed and produced `dist/assets/index-DK6Qa0WL.js` and CSS. PowerShell redirected Vite's warning stderr as NativeCommandError and reported wrapper exit 1; the native child exit code was not captured. This is recorded as a build-wrapper anomaly, not an observed native exit-0 claim. The build was deliberately not repeated.

## 8. Remaining security gaps

Verified application admin MFA remains unavailable. Therefore no real approval can be granted through HTTP; a seller beta that requires real review decisions is operationally blocked. Private identity-evidence collection, scanning/quarantine, reviewer evidence policy, retention/deletion and safe resubmission are also absent and remain disabled. Live GST, email/recovery delivery and prepaid UPI remain disabled. There is no claim of real seller verification.
Production IAM/host/container/DB least privilege, TLS/security headers, live Nginx route matching, secrets management, encrypted backups, monitoring/alerts, abuse capacity and restore operations require separate deployment evidence. No AWS or production checks were performed. Audit append-only enforcement assumes the application does not have database-owner powers in production; production grants need verification. Signed business photo delivery is not a private identity-document system.

## 9. Remaining functional gaps

Real review decisions await MFA. General chat, support-ticket lifecycle, business-wide seller pause, comprehensive refunds/service collection accounting, independent booking-request acceptance/rescheduling, fully comprehensive unsaved protection and the known combined service pagination limitation remain. Live GST/recovery cannot be presented as working. No new browser/device visual acceptance or real-user upload reproduction was performed. Existing accepted-engagement scheduling is retained as a historical obligation, not enabled as a new buyer checkout.

## 10. Failed, corrected and intentionally omitted checks

Expected red tests initially failed for admission policy, review lifecycle/publication gates, missing UI status component, exact proxy limit and review regressions. Six independent-review regressions reproduced legacy order interruption, four material-edit bypasses and historical property resolution denial; a separate public-property read-lock test also failed before correction. All are included in the final passing 30-case suite.
Earlier compatibility runs exposed old synthetic fixtures without business approval and a missing SQLite review-event table. Fixtures were updated to use actual domain approval with synthetic authority; assertions were retained. The final nationwide fixture was corrected to approve its final radius before national visibility, rather than weakening material-edit invalidation.
One intermediate UI run used unsupported `--minWorkers` and ran no tests. Its corrected run demonstrated the two new UI failures and one 5-second timeout under concurrent local load. Final focused frontend execution used one vmThreads worker and a 15-second timeout; all 51 passed. Some earlier commands were affected by Windows sandbox/OneDrive patch or native stderr handling; actual file contents and test results, not patch messages, determine the final claims.
The migration safety stop and production-build wrapper anomaly are disclosed above. Intentionally omitted: full regression suites, real provider/document tests, live Nginx `nginx -t`, AWS/EC2/deployment checks and fresh browser/device screenshots. No skipped security case is silently counted as passed.

## 11. Localhost readiness

Backend started as one guarded loopback process; `GET /api/v1/health` returns 200 and `GET /api/v1/ready` returns 200 with schema 0021. Existing outbox backlog is 22 pending, zero failed; live email remains disabled and no delivery was triggered. Owned process IDs/logs are in `.superpowers/phase7b/processes.json`.
Actual local seller-only mode is OFF; the original `.env` was preserved. `/api/v1/auth/policy` reports seller_only_beta=false. Its live_transactions_enabled flag describes the access-mode boundary only, not payment/GST/provider readiness. The local demo is not an activated seller-only pilot. Real invitations/operator identities must be configured and independently accepted before pilot activation; no identities are printed here. No login, refresh, order creation or other state-changing local smoke test was used. Frontend `http://127.0.0.1:5173/seller` returned HTTP 200 with the SPA root after an initial cold-start timeout. The backend is at `http://127.0.0.1:8000`. This is HTTP readiness, not a browser/layout acceptance claim; details are in `localhost.json`.

## 12. Updated requirement completion matrix

This matrix includes the 45 functional items in the Phase 7A attachment and ten explicit security/deployment controls. COMPLETE refers to the stated code/guard behavior, not production readiness. Inherited items use the earlier seller reports plus the focused compatibility checks; unrelated features were not fully re-audited. BLOCKED capabilities remain disabled, not silently treated as implemented.

| # | Requirement | Status | Evidence / limit |
|---|---|---|---|
| 1 | Individual / homemade registration | COMPLETE | Persisted onboarding; invited registration and ownership checks. |
| 2 | Registered-business registration | COMPLETE | Existing business type and onboarding validation retained. |
| 3 | Business name and categories | COMPLETE | Persisted profile and category validation; focused seller tests. |
| 4 | Document eligibility and submission | BLOCKED | Sensitive document collection disabled; policy/private storage outstanding. |
| 5 | Secure document resubmission | BLOCKED | No approved private document workflow. |
| 6 | Manual identity-document verification | BLOCKED | No evidence collection or verification authority; no identity marked verified. |
| 7 | GST validation and manual verification | PARTIAL | Format/checksum retained; manual mutations disabled pending MFA; live provider disabled. |
| 8 | Business approval/rejection/pending lifecycle | PARTIAL | States, audit, reasons and concurrency implemented; HTTP decisions intentionally unavailable pending MFA. |
| 9 | Onboarding checklist | PARTIAL | Uses real business approval; document requirements remain unresolved. |
| 10 | Seller activation restrictions | COMPLETE | Shared approval checks across publication and new commerce; suspension tested. |
| 11 | Product creation/editing/deletion | COMPLETE | Existing owned CRUD/archive retained; compatibility tests. |
| 12 | Product image uploads | PARTIAL | Security/persistence tests pass; prior reported browser-specific issue not reproduced here. |
| 13 | Product categories/pricing/descriptions | COMPLETE | Existing validated contracts and persistence retained. |
| 14 | Inventory management | COMPLETE | Stock guards and cancellation restoration retained in focused compatibility tests. |
| 15 | Listing moderation | COMPLETE | Independent listing approval plus business approval; stale lock ordering tested. |
| 16 | Order management | COMPLETE | Owned history and legacy acceptance preserved; new acceptance gated. |
| 17 | Cancellation and stock restoration | COMPLETE | Existing historical cancellation and inventory behavior retained. |
| 18 | Service creation/editing | COMPLETE | Draft preparation and existing moderation flow retained. |
| 19 | Creative/professional categories | COMPLETE | Existing domains/categories retained; no role promotion. |
| 20 | Video/photo editing services | COMPLETE | Existing supported service categories retained. |
| 21 | Enquiries/quotations | COMPLETE | Participant ownership and approval guards; buyer access denied in beta. |
| 22 | Booking requests/rescheduling | PARTIAL | Existing accepted-engagement scheduling retained; no independent request lifecycle or in-place cancelled rescheduling. |
| 23 | Availability/scheduling | COMPLETE | Existing hours/blocked dates/conflict checks retained; seller persistence compatibility. |
| 24 | Service completion | COMPLETE | Accepted work remains deliverable after suspension; completion checks retained. |
| 25 | Property listings | COMPLETE | Business gate, public filtering, private-address permissions and historical resolution tested. |
| 26 | Delivery radius 1-50 km | COMPLETE | Existing bounds retained; material reach changes invalidate approval. |
| 27 | Nationwide eligibility restrictions | COMPLETE | Business approval plus genuine fresh LIVE GST, ownership and eligibility required; shipping radius independent. |
| 28 | Payment history/earnings accuracy | PARTIAL | Existing attestation distinctions retained; refunds and service collection accounting incomplete; prepaid disabled. |
| 29 | Monthly/lifetime statistics | COMPLETE | Existing IST/all-record aggregates retained; focused seller tests. |
| 30 | Verified customer reviews | COMPLETE | Existing completed-order/service ownership requirements retained; not identity verification. |
| 31 | Seller platform feedback | COMPLETE | Existing private feedback implementation retained; no unrelated changes. |
| 32 | Messages/notifications | PARTIAL | Participant correspondence and recipient notifications exist; general chat absent. |
| 33 | Support/complaints | MISSING | No owned support-ticket lifecycle; existing support content only. |
| 34 | Pause/reactivate business | PARTIAL | Individual listing availability exists; no business-wide seller pause control. |
| 35 | Registered account information | COMPLETE | Existing owned account data retained. |
| 36 | Business profile | COMPLETE | Canonical and legacy material edit paths now invalidate stale reviews. |
| 37 | Profile/logo/cover media | COMPLETE | Owned non-sensitive photo slots retained; edits invalidate approval; proxy template corrected. |
| 38 | Personal wallpaper | COMPLETE | Existing local wallpaper behavior retained; no redesign. |
| 39 | Wallpaper readability/positioning | COMPLETE | Previously approved behavior retained; focused seller UI tests pass; no new visual claim. |
| 40 | Password change/recovery | PARTIAL | Existing security controls retained; live recovery delivery remains disabled. |
| 41 | Sessions/logout | COMPLETE | Current DB role/admission rechecked; buyer refresh revocation and session compatibility tested. |
| 42 | Seller/creative switching | COMPLETE | Workspace navigation retains SELLER identity; role escalation rejected. |
| 43 | Pagination | PARTIAL | Existing bounded page controls retained; service combined more-flag limitation remains. |
| 44 | Unsaved form protection | PARTIAL | Existing scoped protection retained; browser Back/all forms not comprehensively guarded. |
| 45 | Responsive layout | PARTIAL | Approved layout retained; no new browser/device visual acceptance run. |
| 46 | Seller-only admission and marketplace boundary | COMPLETE | Nonempty invitation configuration; DB-role checks, refresh denial, public route block and normal-mode tests. |
| 47 | Server-side business authorization | COMPLETE | Publication/new-order gates and historical-obligation exceptions verified. |
| 48 | Admin MFA operational readiness | BLOCKED | No verified application MFA issuer; privileged review mutations always return 503. |
| 49 | Private identity-document security | BLOCKED | Collection disabled; no private evidence/quarantine/review/retention implementation claimed. |
| 50 | Live GST provider readiness | BLOCKED | Provider disabled; credentials/vendor acceptance unavailable. |
| 51 | Live recovery/email readiness | BLOCKED | Email and recovery delivery disabled; no provider activation. |
| 52 | Review audit/concurrent decisions | COMPLETE | Version conflicts, rollback, self-review denial; PostgreSQL UPDATE/DELETE/TRUNCATE rejection. |
| 53 | Migration/record preservation | COMPLETE | Full backup, checksum, actual isolated restore, upgrade rehearsal and locked local preservation checks passed. |
| 54 | Nginx business-photo correction | COMPLETE | Exact three photo-slot upload routes use 5m; global 256k/security headers/rate limits retained; template test only. |
| 55 | Production infrastructure/deployment readiness | PARTIAL | No AWS/live EC2 inspection, nginx runtime validation, deployment or production acceptance authorized. |

Current matrix totals: 34 COMPLETE, 7 BLOCKED, 13 PARTIAL, 1 MISSING. No not-applicable items. These totals are a scope/accounting aid, not a security-readiness percentage.

## 13. Actual elapsed implementation time

Implementation began approximately 12:33 IST (07:03 UTC). Report checkpoint: 13:29:09 IST (07:59:09 UTC), approximately 56 minutes elapsed, including tests, review fixes, backup rehearsal and local migration. This is wall time, not uninterrupted CPU time. The 3 PM checkpoint and 4:30 PM deployment preparation do not waive any gate.

## 14. GO / NO-GO

GO for local review of the Phase 7B implementation and synthetic test evidence. NO-GO for real approval processing, seller-only EC2 deployment or public production launch: MFA is unavailable, local pilot mode is not activated, private verification and provider workflows remain disabled, and live infrastructure acceptance is unverified. The repository template is not a deployed control.

Final evidence/report verification finished at 13:30:19 IST (08:00:19 UTC), approximately 57 minutes after the implementation start. Changed Python sources compile, patch whitespace validation passes, 34 original untracked files remain identical, both localhost endpoints respond, and the requested report is saved.

Phase 7B implementation stops here. No Phase 7C MFA implementation, real verification, commit, push or deployment was started.
