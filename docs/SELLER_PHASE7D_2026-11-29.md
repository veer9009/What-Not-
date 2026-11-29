# Seller Phase 7D — recovered document-security candidate

Verified 29 November 2026 (Asia/Calcutta). **Mandatory local Phase7D acceptance passed, with operational limitations below. Production NO-GO.** Phase7E proceeds under the overnight authorization.

## 1. Recovered state and authorization
Branch `feature/seller-dashboard-20261128`, starting HEAD `0760434b9d0afa560325ffa830f6af7356979982`. Existing Phase7B/C/D changes preserved in place. The new overnight request authorizes automatic successful-phase continuation, superseding the older stop-before-7E instruction. The supplied attachment is truncated after “These references”; no unseen deployment instructions are assumed.

## 2. Collection policy and scope
Actual collection remains disabled, with no categories, legal eligibility or retention periods invented. JPEG/PNG only; PDF disabled. No real PAN/Aadhaar/business evidence collected. Manual GST outcomes remain separate from LIVE verification and business/listing/account approval. Seller visuals preserved.

## 3. Recovered worker evidence
Existing storage/scanner, frontend, browser fixture and source-review artifacts were recovered under `.superpowers/phase7d/`; no worker implementation restarted. Prior storage/UI logs are retained as historical evidence. Current verification below supersedes them only where rerun. The old progress ledger had never marked implemented tasks complete and was corrected with a resume checkpoint.

## 4. Security corrections
Scoped SQL queue now exposes assigned failed scans and historical versions with bounded pagination. Owner metadata access is audited. Seller HTTP operations pass the authenticated session family and recheck it after owner locks, including after body buffering. Maintenance permits suspended-owner cleanup and uses expiry as the retention start. Bounded traversal returns `next_offset`; callers must follow it to exhaustion, including through pages with zero eligible records. Tombstones stay in traversal to prevent deletion from shifting offsets.

## 5. Crash reconciliation and retention
Persisted upload intent still precedes encrypted storage writes. Aged RESERVED intents and attached unpromoted canonical stages are reconciled under document locks, honoring holds. Successful rescan retires older attached content. Independent review found an overbroad historical cleanup rule; a regression reproduced early deletion before retention, then passed after restricting never-promoted superseded cleanup to non-CLEAN versions. Successfully promoted CLEAN historical content retains its captured policy deadline. One-hour orphan grace is an engineering crash bound, not a legal retention policy.

## 6. Maintenance and proxy
`scripts/seller_document_maintenance.py` requires explicit local database confirmation, development environment, disabled external providers, local private storage and a ready explicit policy. Dry-run default, bounded limit/offset and non-sensitive summary only. Actual maintenance against real evidence was not executed. Nginx exact private upload permits 5MiB while global 256KiB remains; real seller profile and admin document pages receive no-store. Live nginx runtime is unverified.

## 7. Test evidence
Native child status is durably captured by `.superpowers/phase7d/run_check.py` into paired logs/JSON. Initial review regressions: 10 failed/28 deselected. Operations baseline: 11 failed/59 passed, including missing CLI/helper/proxy policy and policy-version bound. Final operations/storage: **70 passed**, exit0. Document persistence batch: **37 passed/1 failed**, exit1; failure was a stale crash fixture aging only document creation while the corrected implementation ages its intent. Corrected fixture plus unpromoted/clean-history regressions: **4 passed**, exit0. These are aggregate final-plus-correction results, not an all-green full rerun. Migration test: **1 passed**, exit0. Admission/MFA configuration/business compatibility: **31 passed**, exit0. All retain actual failure logs. Full integrated backend/PostgreSQL/deployment regression remains Phase7F work.

## 8. Frontend and build evidence
Seven-file selection: 26 passed, two administrator tests timed out at five seconds. Only those two were rerun with one worker/30-second timeout: **2 passed**, exit0; no product change was made to hide timeouts. TypeScript `tsc -b`: exit0. Production Vite build: native exit0, 6.74 seconds reported by Vite, >500kB chunk warning retained. The wrapper then hit Windows cp1252 printing failure after saving native0; JSON and generated artifacts establish build success, not the outer wrapper acknowledgment. Wrapper stdout encoding was corrected without rebuilding unchanged frontend. 39 build artifacts are hashed in final-integrity.json.

## 9. Browser evidence
Final corrected production artifact: actual Chrome, real isolated API and PostgreSQL, **9 checks passed**, native exit0, isolated cleanup passed (`browser-corrected.*`, `browser-results.json`). Covered disabled intake/no picker; policy-enabled synthetic upload and two scans; 390/768/1440px document form widths; genuine MFA scoped queue; approval; hold/release with blocked deletion; deletion and retained historical metadata; no sensitive browser persistence. Final fixture recorded 17 audit events and DELETED evidence. Earlier fixture invitation emails were invalid; restricted Chrome/Edge renderers timed out. An approved external-sandbox probe established renderer permissions as the cause; the approved journey then exposed a real paginated-queue parsing defect. The regression failed first, then the corrected API client selection passed **30 tests**. A second TypeScript check and necessary rebuilt artifact passed native0 (Vite 5.49 seconds). All failures are retained; no failed journey is counted as acceptance. A separate held-upload cleanup regression failed, then passed with the historical-retention regression (**2 passed**) after scheduling obsolete ciphertext for deletion while still honoring the physical legal hold. The fixture uses generated pixels, temporary encrypted storage, genuine application MFA and simulated local ClamAV protocol outcomes. No actual antivirus certification, AWS operation or physical-device testing is claimed.

## 10. Database and backup
Read-only actual revision recovered as 0022. External backup `C:/Users/DELL/WhatNot-Local-Backups/seller-phase7d-20261129T171452Z/whatnot_app_dev_before_0023.dump`, adjacent verification.json: archive checksum/readability, actual isolated full restore, 0022→0023 rehearsal and original record/sequence fingerprints passed, native0. SHA-256 `2ba880c18098860f8ba27bcff72fb0d48398517d57157b8cc776d78c03f4ddb6`. Guarded local apply subsequently passed native0 with migration/archive hashes and ACCESS EXCLUSIVE preservation checks. **Actual revision 0023**, 39 original application tables/records/sequences preserved; six document tables empty. Independent post-apply read-only fingerprints/sequences and archive hash still match (`post-migration.json`); health/readiness/policy through TestClient returned200, anonymous admin documents401. These are in-process HTTP checks, not a claim of restored actual localhost servers. No production database accessed. Private encrypted document objects and media are separate from PostgreSQL backup; empty actual intake does not establish an operational object-backup plan.

## 11. Independent review
Recovered `.superpowers/phase7d/security-review.md` identified cleanup starvation, inaccessible lifecycle metadata, seller revocation race, canonical crash orphan and policy/schema mismatch. One new independent source pass in `security-review-resumed.md` confirmed source corrections and found the early historical-content deletion described above. Its HIGH was reproduced and corrected with a passing focused regression. Review is source-only, not independent suite/browser/backup certification. No second paid review pass was requested.

## 12. Preservation
34/34 original untracked files retain exact hashes; all 117 preexisting work files remain present; `.env` hash unchanged. 81 changed/new Python files compile in memory. `git diff --check` exit0. No reset, clean, stash or deletion of original work. No commit/push yet at this checkpoint. Evidence/build hashes live in ignored final-integrity.json.

## 13. Updated 55-row requirement matrix
Inherited rows use Phase7B/C evidence and are not a new complete audit. COMPLETE refers to stated implementation, never production acceptance. No completion percentage is asserted.

| # | Requirement | Status | Evidence / limit |
|---|---|---|---|
| 1 | Individual / homemade registration | COMPLETE | Persisted onboarding; invited registration and ownership checks. |
| 2 | Registered-business registration | COMPLETE | Existing business type and onboarding validation retained. |
| 3 | Business name and categories | COMPLETE | Persisted profile and category validation; focused seller tests. |
| 4 | Document eligibility and submission | PARTIAL | Policy-based JPEG/PNG pipeline implemented and synthetic-tested; actual intake remains disabled pending approved policies and operations. |
| 5 | Secure document resubmission | COMPLETE | Immutable replacement, optimistic versions, concurrency and no approval inheritance tested with synthetic documents. |
| 6 | Manual identity-document verification | BLOCKED | No actual collection, approved legal policy, real reviewer assignment or identity verification authorized. |
| 7 | GST validation and manual verification | PARTIAL | Separate MFA-scoped MANUAL outcomes implemented/tested; cannot grant LIVE or nationwide eligibility. Live provider disabled. |
| 8 | Business approval/rejection/pending lifecycle | COMPLETE | Phase7C genuine MFA review issuer and Phase7B approval lifecycle retained; separate from document decisions. |
| 9 | Onboarding checklist | PARTIAL | Truthful disabled-policy checklist and document states integrated; actual requirements await approved policy. |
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
| 40 | Password change/recovery | PARTIAL | Phase7C authenticated password change/session revocation retained; recovery delivery remains disabled. |
| 41 | Sessions/logout | COMPLETE | Current DB role/admission rechecked; buyer refresh revocation and session compatibility tested. |
| 42 | Seller/creative switching | COMPLETE | Workspace navigation retains SELLER identity; role escalation rejected. |
| 43 | Pagination | PARTIAL | Existing bounded page controls retained; service combined more-flag limitation remains. |
| 44 | Unsaved form protection | PARTIAL | Existing scoped protection retained; browser Back/all forms not comprehensively guarded. |
| 45 | Responsive layout | PARTIAL | Approved layout retained; no new browser/device visual acceptance run. |
| 46 | Seller-only admission and marketplace boundary | PARTIAL | Seller-only enforcement passes isolated tests; actual local .env remains OFF and must be configured for release. |
| 47 | Server-side business authorization | COMPLETE | Publication/new-order gates and historical-obligation exceptions verified. |
| 48 | Admin MFA operational readiness | PARTIAL | Phase7C MFA architecture/tests retained; actual key injection/enrollment ceremony remains an operational gate. |
| 49 | Private identity-document security | PARTIAL | Dedicated encrypted storage/scanner/quarantine/MFA/version/retention controls implemented; production controls and real policies unverified. |
| 50 | Live GST provider readiness | BLOCKED | Provider disabled; credentials/vendor acceptance unavailable. |
| 51 | Live recovery/email readiness | BLOCKED | Email and recovery delivery disabled; no provider activation. |
| 52 | Review audit/concurrent decisions | COMPLETE | Version conflicts, rollback, self-review denial; PostgreSQL UPDATE/DELETE/TRUNCATE rejection. |
| 53 | Migration/record preservation | COMPLETE | External backup, isolated restore/rehearsal, locked local0023 apply and independent post-apply record/sequence/hash checks passed. |
| 54 | Nginx business-photo correction | COMPLETE | Exact 5MiB private-document upload and sensitive page cache directives added; static template evidence, no live nginx test. |
| 55 | Production infrastructure/deployment readiness | PARTIAL | No AWS or deployment performed; later phases remain gated. |

## 14. Operational blockers and skipped checks
Actual local seller-only beta mode remains OFF; actual administrator MFA keys remain absent and admin access fails closed. Deployment needs explicit invited-seller/operator configuration, dedicated key custody, genuine MFA enrollment, TLS/host/CORS/proxy validation and least-privilege database/runtime grants. Real document collection additionally requires approved legal/privacy/retention policies, private S3/KMS/versioned-deletion controls, local Unix-socket antivirus with current signatures, object/media backups and tested restore deletion suppression. No AWS inspection, live provider/UPI, live GST, real identity checks, physical-device tests or deployment occurred.

## 15. Acceptance and exact next actions
Phase7D local gates passed; continue Phase7E requirement reconciliation and mandatory functionality. Full integrated regression/security, deployment preparation and verified GitHub backup remain later gates. No production release acceptance is implied. Current execution ran approximately22:20–23:04 IST; precise per-command durations are in captured JSON. Original Phase7D implementation began earlier and is not presented as work redone in this resume.
