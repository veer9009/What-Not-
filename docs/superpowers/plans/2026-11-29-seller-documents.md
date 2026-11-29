# Private Seller Documents Implementation Plan

> **For agentic workers:** use executing-plans for the coordinated persistence/API implementation and dispatching-parallel-agents for independently owned storage/scanner and frontend work. One independent whole-change security review before final validation. No commits per owner instruction.

**Goal:** implement the approved Phase 7D private evidence pipeline with actual collection disabled.
**Architecture:** policy/configuration, dedicated encrypted private storage/local scanner, explicit PostgreSQL stages/intents, scoped genuine MFA authorization and separate GST manual outcomes. Each stage commits before external I/O; content access commits audit before returning bytes. Existing business/listing/GST/account categories remain independent.
**Tech Stack:** existing FastAPI/SQLAlchemy/PostgreSQL, cryptography AESGCM, Pillow, boto3, React/TypeScript; no new dependencies.
**Spec:** docs/superpowers/specs/2026-11-29-seller-documents-design.md, owner approved “Approve and implement”.

## Global constraints

Preserve branch/HEAD and117 existing work-file hashes, all34 original files, actual `.env`, old migrations and records. No reset/clean/stash/commit/push/AWS/deployment/real documents/live providers. Actual collection stays disabled; JPEG/PNG only, PDF disabled. No invented legal policy/period. Caps5MiB/file,10 current categories,50 retained versions/seller. Production scanner Unix IPC, synthetic nonproduction loopback protocol fixtures only. Final report all15 sections plus55-row seller matrix. Stop before Phase7E.

## Review focus

- Storage write then DB failure/crash: persisted generated intent allows bounded cleanup; no untracked/public object.
- Scan finishes after replacement or policy change: no promotion of stale version and no inherited approval.
- MFA reset/suspension or scope change during lock wait: recheck stored authority after sorted user/document locks.
- Hold races with deletion and S3 delete markers: no physical removal under hold and no false DELETED claim.
- Intake disabled with existing evidence: safe metadata and authorized retention/deletion remain possible; no upload UI or content permission bypass.

## Shared interfaces

New `app/documents/policy.py`: `DocumentSecurity` Pydantic nested settings (`Settings.document_security` / WHAT_NOT_DOCUMENT_SECURITY JSON), `CategoryPolicy`. Fields: collection_enabled:false, policy_version/approval/privacy_notice_reference/privacy_notice_version/retention_policy_reference optional, categories map; category label/explanation/allowed_for/required_for/formats/max_bytes/retention_seconds/approval_validity_seconds; reviewer_assignments `{admin_id:{seller_id:[category_slug]}}` including reserved `gst-manual`; max_current_categories<=10,max_versions<=50. Dedicated active_key/encryption_keys, local_directory, storage:local|s3, s3_bucket/region/kms_key_id, scanner_unix_socket/scanner_host:127.0.0.1/scanner_port/scanner_timeout. Methods `category(slug,entity_type)`, `scoped(reviewer,owner,category)`, `ready()`, `public()`, `validate_environment(environment,other_key_material)`; use safe ValueError/config messages. Real activation prerequisites in spec. No real default categories/retention.

New `app/storage/documents.py`: `DocumentStorageError`, `get_document_storage(policy,environment)`; storage `put(key,ciphertext)->version_id|None`, `get(key,version_id=None)->bytes`, `delete(key,version_id=None)->None`; generated32hex keys only, bounded ciphertext<=5MiB+1KiB. AES helpers `encrypt_document(policy,owner,id,version,purpose,raw)->(key_id,ciphertext)` and `decrypt_document(...,key_id,ciphertext)->bytes`; purpose quarantine/canonical. Dedicated keyring validated independently; existing keys never reused. Exact versioned S3 deletion, orphan fallback HEAD of exact owned key, never delete-marker-only success.

New `app/documents/scanner.py`: `ScannerUnavailable`, `MalwareDetected`, `ClamAvScanner(policy,environment).scan(raw)->None` raises typed generic errors. New `app/documents/validation.py`: `validate_filename(name)`, `canonical_document(raw,content_type,category)->(canonical_bytes,media_type)`; strict JPEG/PNG signature/container/decode, no trailing executable bytes, limits and metadata stripping. Tests simulate ClamAV wire outcomes only.

API base `/api/v1`:
- GET `/sellers/me/documents`: `{collection_enabled,disabled_reason,policy,entity_type,classification_version,head_versions:{category:version},documents:[metadata],manual_gst}`. policy public includes version,privacy_notice_reference,privacy_notice_version,categories array with id,label,explanation,allowed_for,required_for,formats,max_bytes. Classifications INDIVIDUAL/REGISTERED_BUSINESS.
- PUT `/sellers/me/documents/classification` `{entity_type,expected_version}` -> summary. Changed classification supersedes current versions; only intake enabled.
- POST `/sellers/me/documents/upload?category=...&expected_version=N` raw bytes, Content-Type and `X-Document-Filename` safe basename -> metadata. Uses selected profile classification. Head version is submission counter,0 without prior version.
- GET `/sellers/me/documents/{id}/content` authenticated attachment; POST `/{id}/deletion-request` `{expected_revision}` -> metadata.
- GET `/admin/documents?offset=0` scoped queue `{items:[metadata]}`. Every document metadata includes id,seller_id,category,entity_type,version,revision,is_current,status,scan_status,policy_version,reason,created_at,reviewer_id,reviewed_at,expires_at,legal_hold,deletion_requested_at. No blob identifiers or filenames.
- GET `/admin/documents/{id}/content`; POST `/{id}/review` `{expected_revision,outcome:APPROVED|REJECTED,reason?}`; POST `/{id}/rescan` `{expected_revision}`; POST `/{id}/hold` `{expected_revision,enabled,reference}`; POST `/{id}/delete` `{expected_revision,reference}`. Require fresh real stored MFA and assigned owner/category. Rescan only pending/failed quarantined version, never an approved record in place.
- POST `/admin/documents/sellers/{seller_id}/gst-manual-review` `{gstin,checked_at,expected_version,outcome:APPROVED|REJECTED,reference,reason?}` -> manual metadata `{method:MANUAL,outcome,version,reviewer_id,reviewed_at,reference,reason}`. Requires `gst-manual` scope; binds current stored GSTIN+checked_at. Never changes LIVE GST state or nationwide eligibility.

Clients keep sensitive bytes only in file memory/temporary Blob URLs immediately revoked, never localStorage/sessionStorage/public URLs. Download uses authenticated fetch, generated filename and no-store. Upload uses existing XHR progress/auth handling. Full URLs/paths/keys/documents never enter logs/analytics.

## Task1: policy, encrypted storage, scanner, validation (independent worker)

Files: new app/documents/{__init__,policy,scanner,validation}.py, app/storage/documents.py, backend/tests/test_document_security.py. Worker owns only these; root owns Config integration.
- [ ] Write RED unit tests: empty disabled policy, activation missing references/key/scanner, key reuse, image signatures/size/trailing data, unsafe filename/traversal, pixel/animation bounds, metadata removal.
- [ ] Implement interfaces above with existing libraries. Local storage rejects links/reparse/overwrites; production local forbidden; S3 explicit SSE-KMS, version IDs, no presigning/ACL/public access/custom endpoint.
- [ ] RED/GREEN wire tests for clean/positive/unavailable/malformed/timeout bounded local scanner and mocked S3 exact-version deletion. No AWS/real scanner calls.
- [ ] Run `backend/.venv/Scripts/python.exe -B -m pytest backend/tests/test_document_security.py -q`; expected all pass. Report actual counts and any deviations. No build or edits to shared root files.

## Task2: persistence, stages and lifecycle (root)

Files: new app/models/seller_document.py, app/services/seller_documents.py, alembic/versions/0023_seller_documents.py; modify models imports, core/config.py, db/schema.py, persistence_schema_runner.py. Tests new tests/persistence/test_seller_documents.py,test_seller_documents_migration.py.

Models: SellerDocumentProfile(owner PK FKusers,classification,version); DocumentHead(owner/category PK,version counter); SellerDocument(id32hex,owner FK,category,classification,version unique per owner/category,revision,current partialunique,status/scan/policy/decision/expiry/hold/deletion-request fields, encrypted storage refs in private JSON); DocumentBlobIntent(id/key/owner/doc/purpose/state/timestamps/storage-version, durable before storage, independent nullable-free FK design to support crash reconciliation); append-only DocumentAudit with minimum safe metadata; ManualGstReview append-only perowner/version with source MANUAL.

`DocumentCoordinator(engine,settings,storage=None,scanner=None)` owns explicit short transactions on fresh sessions. HTTP authentication performs no user write lock; coordinator rechecks active roles and genuine MFA in each transaction. This avoids committing inside the existing dependency's transaction. All involved user locks sorted before head/document. Counts under owner lock. Blob intent and quarantined version commit before put/scan; storage operations bounded and scanner I/O outside locks. On completion recheck current state/head/policy, then attach canonical blob and promote clean current version. Failed/superseded canonical intents are cleaned idempotently; malware original remains encrypted/quarantined under retention/hold.
- [ ] RED tests for disabled/ownership/intake/classification, scanner fail-closed/state/approval separation and encryption with isolated committed synthetic fixtures.
- [ ] Implement staging, fresh policy/head checks, per-action durable quotas, canonical-only retrieval and audit-before-bytes, replacement supersession, no approval inheritance.
- [ ] RED/GREEN concurrent scan/replacement, review/replacement, reset/review wait and hold/delete; actual independent PG sessions. Recovery tickets/password-only admins denied by original MFA dependencies.
- [ ] Implement request-only single-version deletion, fresh-scoped reviewer deletion, explicit-policy retention/expiry and legal hold; pending deletion retry and exact intent-owned orphan cleanup. Keep metadata tombstones and honest storage failure states.
- [ ] Add0023 constraints/indexes/append-only triggers; test migration no default documents/verification, old rows/sequences unchanged. Historical migrations untouched.
- [ ] `backend/.venv/Scripts/python.exe -B backend/persistence_schema_runner.py --phase7d-checks`: isolated schemas only; expected targeted green. No local migration yet.

## Task3: routes, GST, operator cleanup and proxy (root)

Files: new app/api/routes/seller_documents.py, schemas/seller_documents.py, scripts/seller_document_maintenance.py; modify main.py, backend/.env.example, deploy/nginx/whatnot.conf.template, .gitignore. Consumes task1/2 interfaces and exposes Shared API.
- [ ] RED route tests unauthorized/crossseller/UUID traversal, body bound, public retrieval, unscanned/recovery/password-only/scoped reviewer, audit failure and no-store; implement minimal raw upload/auth attachment endpoints.
- [ ] RED/GREEN manual GST expectedversion/currentnumber binding/rejection reason/MFA scope; keep existing LIVE checks unchanged.
- [ ] Dry-run-default cleanup CLI: confirmed target, explicit apply, bounded batches, audited system retention actions, no arbitrary directory/bucket enumeration/deletion. Missing policy/hold forbids removal; no live run on real documents.
- [ ] Nginx exact document upload5MiB exception, global256KiB retained, no-store seller profile and minimal review pages, existing headers/rate limits preserved. Test template only; no deployment.

## Task4: seller/reviewer UI (independent worker)

Files: new src/api/sellerDocuments.ts, components/SellerDocuments.tsx, pages/AdminDocuments.tsx and tests; modify SellerBusinessProfile.tsx,SellerSetupChecklist.tsx,App.tsx,Shared.tsx only within feature integration. Worker reads task1 policy fields and Shared API above; no backend changes.
- [ ] RED UI tests collection-off no picker, approved-category/classification/privacy explanations, progress/errors, pending/rejected status and safe versioned resubmission, review scoped/non-sensitive no persisted data.
- [ ] Implement real API helpers and minimal responsive panels matching existing design. Disabled view is truthful. Context checklist says policy pending rather than falsely completed; category states do not change business/GST/listing/account badges.
- [ ] Add minimal assigned admin page with authenticated download, review/hold/delete and manualGST form; existing MFA reauth link. No full dashboard/buyer redesign.
- [ ] Run only focused frontend tests and TypeScript; report counts. No production build by worker.

## Task5: security review, safe local migration and final validation

- [ ] Independent fresh reviewer audits product changes against approved spec; resolve findings with specific RED/GREEN tests. No production access or repeated whole-suite runs.
- [ ] Focused Phase7D plus relevant Phase7B/7C compatibility and affected frontend pass; TypeScript and final build native captured0 after findings. Verify artifacts/hashes; disclose failures.
- [ ] Reuse proven0022 backup helper pattern for scripts/seller_phase7d_database.py (0022→0023). Stop only verified owned processes. Backup/checksum/archive, real isolated restore/rehearsal/record-sequence fingerprints, then guarded locked transaction local apply only if gates pass; restore owned localhost with providers/actual intake off and MFA fail-closed.
- [ ] Actual isolated browser/API synthetic document flow with genuine admin MFA and controlled local wire scanner; actual localhost disabled-collection view/readiness. No sensitive screenshots or request logs.
- [ ] Final preservation checks/changedPython compile/whitespace; report all15sections, full55row matrix, real elapsed time, failures/skips/configuration dependencies. Preserve ignored evidence and no auto commit/push. STOP Phase7D.

## Rulings and execution authorization

The owner's “Approve and implement” authorizes this implementation; do not add another approval checkpoint for routine plan execution. Work in the existing named feature checkout: moving to a clean worktree would omit the required uncommitted7B/7C dependencies, and owner requires their preservation. No commit steps. Independent workers are explicitly dispatched under dispatching-parallel-agents for non-overlapping files; root integrates shared contracts and one final independent security assessment. These choices preserve the prior working pattern without repeating completed features.
