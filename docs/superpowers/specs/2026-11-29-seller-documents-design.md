# Phase 7D: private seller documents and verification

Status: proposed for owner approval. No Phase 7D product code, dependencies or migration applied.
Source: owner's Phase 7D attachment, 29 November 2026. Baseline evidence: ignored `.superpowers/phase7d/baseline.json`.

## Intent and boundaries

Build a dedicated private evidence pipeline and minimal seller/reviewer tools while keeping actual document collection disabled. Preserve all uncommitted Phase 7B/7C work, existing records, seller design, optional GST for eligible local selling and nationwide restrictions. Business approval, document decisions, GST outcomes, listing moderation and account activation remain independent. A document approval never writes legacy seller `is_verified`, activates an account or approves another category.

Preflight confirms branch `feature/seller-dashboard-20261128`, HEAD `0760434b9d0afa560325ffa830f6af7356979982`, actual local revision0022, 117 existing work files recorded and 34 original untracked hashes unchanged. Phase 7C independent source review completed with no outstanding reported Critical/Important/Minor findings. Its production limitations remain: no real MFA keys/bootstrap locally, no deployment evidence, no physical authenticator acceptance. These block real privileged operation/collection, while isolated synthetic development can proceed with the genuine MFA flow.

No real identity documents (including Aadhaar or PAN), live scanner service activation, external scanning service, AWS access/provisioning, deployment, live email/UPI/GST, production DB changes, destructive Git operations, commits/pushes or Phase 7E. Preserve actual `.env` and localhost configuration. No legal retention period or legally required identity category is invented.

## Approaches and proposed selection

1. **Recommended: all uploads/downloads pass through the authenticated API**, with a separate encrypted quarantine store, local ClamAV protocol boundary, policy/ownership checks, scoped MFA reviewers and committed access audit before response delivery. Fits existing FastAPI/PostgreSQL/cryptography/Pillow/boto3 dependencies. Requires careful storage/DB reconciliation and bounded file processing.
2. Direct browser/object-store transfer and signed downloads reduce API bandwidth but introduce bearer URLs and make per-access authorization/audit harder. They conflict with the requested document-access boundary and are excluded.
3. A separate document vendor could supply scanning/workflows but would introduce external sensitive-data processing and approvals absent here. Excluded.

Thus the API-mediated approach is the only proposed approach matching the current restrictions. The owner approves this document before implementation. Choices below are engineering proposals, not previously approved legal/operational policies.

## Policy and activation

Add a dedicated collection-enabled setting default false. The real local application keeps it false; it exposes truthful disabled-policy status with no usable uploader. Synthetic test settings explicitly enable a test-only policy in isolated schemas/storage. No request header, role switch, hidden endpoint or scanner bypass enables collection.

Policy is versioned configuration, not hardcoded identity law. It defines seller classification (`INDIVIDUAL` or `REGISTERED_BUSINESS`, separate from PRODUCT/SERVICE capabilities), allowed category identifiers and explanations, required/optional categories per classification, permitted formats, bounded file/count limits, privacy-notice reference/version, approval reference, retention dispositions and reviewer assignments. No default real-document categories or required GST. Synthetic policy categories are explicitly synthetic and never become production legal requirements.

Enabling real collection requires approved eligibility/privacy/retention references, configured dedicated encryption keys/private production storage/local scanner, HTTPS production transport and explicit reviewer scope. This phase supplies the architecture and configuration validation, but does not activate real collection or approve those policies. Aadhaar/PAN categories are not shipped as enabled requirements. The UI warns against submitting them or sending evidence through marketplace messages/photos. There is no claim that file content can automatically identify every mislabelled sensitive identity document.

Reviewer scope is an explicit configuration assignment from existing ADMIN user IDs to permitted seller IDs/categories, with no wildcard/all-sellers default. No unrestricted queue/download exists. Scope changes require the normal controlled configuration reload; account suspension/session revocation remains immediately effective. Assignment is trusted configuration, never seller/request data. This avoids adding a separate administrative role-management project.

Collection-disabled means **intake disabled**, not permission to neglect existing evidence: reject new uploads/replacements and show no uploader. Owners may still see their own safe metadata and make a single-version deletion request. Previously stored content may only be downloaded/reviewed/rescanned when its approved policy, encryption/storage/scanner prerequisites and current ownership/scoped fresh-MFA authorization permit the particular action; defaults have no approved policy/keys/scope and therefore permit no content access or review. Rescanning existing versions cannot create a new version or silently approve them. Holds and authorized deletion/retention maintenance remain available independently of intake, so pausing intake cannot trap old data. Manual GST review is independent of document intake, but retains its explicit assigned-reviewer, fresh-MFA and separate non-LIVE record requirements. These are proposed engineering decisions resolving the builder check, not activation of any actual collection/review operation.

## Dedicated upload and validation

New seller document endpoints use existing authenticated SELLER admission and server-side owner lookup. Do not reuse product/business-photo endpoints, media keys, signed URLs, normalizers or storage namespace. Upload raw bytes with a category, expected current version and bounded safe filename metadata; do not retain the submitted filename. Reject separators, traversal, controls, reserved paths and overlong values. Generated opaque identifiers and server-generated attachment names alone reach storage/download headers.

Proposed engineering ceilings: 5 MiB per file, one current document per category, at most10 current categories and at most50 retained versions per seller; policy may tighten them. These are resource limits, not legal retention rules. Size limits apply before full buffering and during parsing; durable per-account/source quotas are independent transactions, including failed requests. Reserve/serialize count checks under owner locks before accepting another version. No arbitrary archive/executable, MIME-header-only acceptance or unbounded decompression.

Initially permit only policy-approved **JPEG and PNG**, checking magic bytes, declared format, full Pillow decode, static single-frame image, dimension/pixel/size ceilings and malformed/trailing executable payload rejection. Remove metadata by storing a canonical image after scanning. Scan original bytes before normalization and canonical bytes before review eligibility. PDF stays explicitly rejected/disabled because no vetted PDF validator/sandbox is installed; a future approved parser is required. The user's specification makes each format conditional on safe validation, so this does not pretend PDF support exists.

Persist encrypted original bytes in private quarantine, never plaintext on disk. Keep plaintext only in bounded process memory for validation/scanning. After clean scan and safe canonicalization, persist encrypted canonical content and discard original content through the same deletion/reconciliation discipline. Malware-positive or unavailable/invalid scanner responses never become reviewable. Do not return raw scanner signatures or submitted names in API errors/logs.

## Malware scanner boundary

Integrate bounded ClamAV INSTREAM over a configured local Unix socket (production) or loopback TCP (non-production synthetic tests only), with explicit time/response/stream limits. Production plaintext uses local kernel IPC, never an unencrypted network socket; browser/API and API/object-store traffic require TLS. No public/external scanner destination, redirects or remote service submission. CLEAN is accepted only for an unambiguous successful response; FOUND remains quarantined with malware-blocked outcome, while unavailable/timeouts/protocol errors produce SCAN_FAILED and a safe generic response. Missing scanner fails closed. Retries require authorized owner/scoped operator action and recheck policy/current version; no 'mark clean' or 'skip scan' operation.

Tests use a controlled local protocol fixture to exercise clean/positive/unavailable responses with synthetic bytes; fixture results are labelled simulated, never operational antivirus certification. Production scanner installation, signature updates, sandbox/resource isolation and readiness remain operator prerequisites. No live scanner is activated by this phase.

## Encrypted storage and retrieval

Create a DocumentStorage interface with put/get/delete and bounded ciphertext operations. Use dedicated AES-256-GCM keyring, random nonce, key identifier and associated data binding seller/document/version/purpose. Never reuse MFA/JWT/recovery keys. No key in Git, reports, URL or API response. Missing/wrong/removed keys fail closed. Document envelope metadata supports later controlled key rotation; no actual production key operation occurs.

Local adapter is restricted to non-production and isolated storage outside public media/root; reject symlinks/reparse points, unsafe ancestors, identifier traversal and overwrites; use exclusive atomic writes and restrictive permissions. Keep any real local document directory ignored. Tests use temporary directories only.

Production S3 adapter uses existing boto3 with a dedicated private bucket/prefix, TLS, Block Public Access, ACLs disabled, explicit SSE-KMS and customer-managed KMS identifier, plus application ciphertext. No custom endpoint/anonymous/public ACL/presigned URL. Credentials come from workload identity; no embedded access key. IAM is restricted to the document prefix/actions and KMS encryption context; scanner has no AWS credentials. All S3 tests use an injected mock client: no credential-chain lookup/network/AWS calls. Document bucket/IAM/KMS/backup obligations, but do not provision or inspect AWS.

For versioned object storage, capture the immutable object version identifier returned by each put, use that version for reads/deletion and require version-deletion permission. A delete marker alone is not evidence of physical ciphertext removal. Any production object-lock/retention refusal leaves deletion pending with a truthful failure outcome. Backups and unrelated retained versions remain a separately documented retention obligation, not silently counted as erased.

Every read goes through authenticated metadata authorization; only clean current reviewable content may be downloaded by its owner or assigned fresh-MFA reviewer. No public route or storage identifier/path is exposed. Return attachment with a generated filename, no-store, nosniff and restrictive content/security headers; no inline active content. Quarantined/failed/deleted data is never downloadable. Metadata APIs contain status/category/version/non-sensitive reason and dates, not blob keys or cryptographic values.

Commit the authorized access audit before response delivery using existing function-scoped transaction dependencies. If audit commit fails, no document body is sent. Storage failures yield a committed generic failed-access outcome rather than rolling back the event; do not log document contents, scanner payloads, file names or credential material. No document contents/identifiers enter analytics or arbitrary access paths in proxy logging.

## Persistence and lifecycle

Sequential additive migration0023: a per-seller/category head/version record, immutable version ownership/content metadata, current status/scan outcome and policy version, retention/expiry/legal-hold metadata and append-only document audit events. Minimum states: NOT_SUBMITTED (virtual without a version), QUARANTINED, SCAN_FAILED, PENDING_REVIEW, APPROVED, REJECTED, SUPERSEDED, EXPIRED, DELETION_PENDING and DELETED. Generated opaque document IDs, positive versions/counts, FKs, ownership, current uniqueness, status/decision-field constraints, mandatory rejection reason and no self-review checks. Preserve SQL NULL constraint correctness learned in Phase 7C.

Submission creates a new quarantined current version and immediately supersedes its predecessor: approval never transfers and the predecessor cannot be silently restored if new scanning fails. Expected-version conflicts reject stale replacement/review. Only clean successfully validated current versions become PENDING_REVIEW; fresh assigned reviewers may approve/reject. Rejected versions may be replaced, not edited in place. Approved versions expire only from an explicitly configured approved validity policy; no invented validity duration.

Sorted involved user locks precede category/head/document locks; scanning/content I/O is staged outside long business locks where possible. Before promoting a scan result, recheck owner, current head/version, policy and pending state under locks. Recheck reviewer active account, current stored MFA, recency and scope after waiting for locks. Reset/suspension during a wait cannot retain authority. Concurrent review/replacement has one valid current-version outcome; audit/content references match that outcome. Do not hold DB locks during unbounded scanner I/O.

Use a persisted upload/cleanup intent and idempotent reconciliation for DB/storage split failures. Unattached/incomplete ciphertext never gains a retrieval reference. Cleanup deletes only identifiers registered in its own intent ledger, never arbitrary directory traversal. Crash after storage write or commit failure leaves a bounded discoverable encrypted intent for retry, not an untracked permanent object. No pretend atomic transaction across PostgreSQL and storage.

## Retention, expiry and legal hold

Approved policy supplies retention durations for rejected, superseded, expired and other applicable evidence; defaults are unset, not legal numbers. Real activation fails if required dispositions/privacy references are missing. Synthetic tests use short explicit durations labelled test-only.

Support audited owner requests and scoped fresh-MFA reviewer deletion, plus guarded offline retention cleanup with dry-run by default, explicit local/target identity and bounded batches. Recheck legal hold/current policy under the same locks before deletion. Only assigned fresh-MFA reviewers can set/release hold with a mandatory non-sensitive reference; no seller hold release. A hold blocks physical deletion, including historical versions, until an authorized release. Policy version transitions do not silently remove a hold or grant prior approval.

An owner request targets **one explicit immutable version** and records a request only; it does not authorize immediate physical deletion. A scoped fresh-MFA reviewer must approve that request under the approved deletion policy, checking hold and required disposition. No implicit category-history/account-wide purge endpoint. Explicit retention-cleanup eligibility is a separate approved-policy path and does not require inventing seller consent or legal periods. Current-version deletion leaves that category unsubmitted without restoring a predecessor. Immediate owner self-deletion or bulk history purge would require a subsequent approved policy change. This is an engineering proposal for this phase, not a claim about legal erasure rights or deadlines.

Deletion marks DELETION_PENDING first, blocks retrieval, then idempotently deletes ciphertext and records DELETED only after success. Storage failure stays pending with audited outcome/retry; missing already-deleted objects are idempotent success. If commit fails after physical deletion, the pending intent is retried safely. Retain minimum non-content tombstone/audit metadata according to approved policy; do not claim historical backups are erased by live deletion. Backup expiry/restores, KMS custody and object versioning/legal hold require documented production controls and suppression on restore so deleted evidence cannot silently return to service.

## Manual GST review

Preserve existing syntax/checksum checks and existing genuine fresh LIVE GST/ownership/eligibility nationwide rule unchanged. Add a separate manual review record with normalized GSTIN binding, method MANUAL, outcome, reviewer/time, expected version, bounded non-sensitive reference and mandatory rejection reason. Assigned active fresh-MFA reviewers only, no self-review. Historical outcomes are auditable and stale records cannot silently approve a newly supplied GSTIN.

Manual outcomes are explicitly labelled manual evidence review, never LIVE automated registry verification; they do not set `gst.source=LIVE`, create automated `verified_at`, or confer nationwide eligibility. Existing LIVE-only eligibility review endpoint remains distinct. No portal scraping, vendor purchase, live GST API or real registration evidence during tests.

## Minimal UI and integration

Preserve seller layout. Replace the existing disabled document panel with accurate policy/status integration in onboarding, Business Profile, verification status and setup checklist. When disabled, explain prerequisites and prohibited alternative channels; no file picker or simulated success. When enabled in isolated synthetic fixtures/approved future deployment, show classification/category explanation, privacy reference, bounded upload progress/cancellation, safe validation errors, scan/pending status, rejection reason and versioned resubmission. State clearly that document decisions do not approve business/GST/listings or activate accounts.

Add only a minimal assigned-record review page/link for administrators: permitted queue, authenticated attachment, versioned approve/reject and hold/deletion controls. Fresh MFA is required for sensitive reads and mutations, with existing reauthentication route. Recovery-only tickets cannot authenticate or reach any document/review action. No full admin or buyer redesign.

## Verification, migration and completion

Use isolated synthetic accounts/documents, generated encrypted storage and the existing guarded PostgreSQL test fixture. RED/GREEN security tests cover every requested mandatory case, scoped queues/access audit and audit failure, unsafe filename/traversal, count/rate budgets, scanner protocol/positive/unavailable, invalid/unscanned retrieval, key material failures, replacement/review/reset/hold/deletion races, incomplete upload cleanup and manual-vs-LIVE nationwide separation. Preserve genuine Phase 7B/7C authorization checks; no production auth bypass or synthetic scanner outcome can leak outside fixtures.

Run focused compatibility/frontend tests, TypeScript and the final build after review fixes. Capture native exit and artifacts using the established wrapper; disclose any actual failure/rebuild rather than inventing a pass. Perform independent security review and resolve findings. Verify actual browser flows on an isolated real API/schema; actual localhost shows collection-disabled truthfully and uses no real credentials/documents.

Before any local0023 apply: timestamped external backup, checksum/archive integrity, actual isolated restore/rehearsal, original-column and sequence preservation, current migration hash, exact local target/providers-off verification and no owned application writers. Apply with locked preservation comparisons in one outer transaction. Never rewrite migrations0021/0022 or other historical files. Restore only owned localhost after safe settings checks. No new document rows/approval for existing sellers by default.

Final report `docs/SELLER_PHASE7D_2026-11-29.md` includes all15 requested items, the full updated55-row seller matrix with evidence-specific statuses, elapsed time, failure/skip/configuration limits and separate local/production GO/NO-GO. No production readiness claim follows from mocked S3/scanner evidence. Preserve baseline hashes and all prior reports; stop before Phase7E.

## Approval requested

Approve the API-mediated pipeline, JPEG/PNG-only initial validation with PDF disabled, explicit scoped reviewer configuration, single-version owner deletion requests requiring reviewer authorization, intake-only disabled semantics, manual GST outcomes that do not alter nationwide eligibility, and unset legal policy/retention with actual collection remaining disabled. The builder check raised deletion authority/scope and disabled-mode semantics; both now have explicit proposed decisions above. No actual policy, retention duration or collection activation is approved by this engineering design alone.
