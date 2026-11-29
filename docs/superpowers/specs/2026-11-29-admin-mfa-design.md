# Phase 7C: administrator MFA and account security design

Status: owner approved in conversation; implemented with final verification evidence in docs/SELLER_PHASE7C_2026-11-29.md.
Source specification: owner's Phase 7C attachment, 29 November 2026.

## Intent and constraints

Secure all administrator access before enabling Phase 7B business decisions. Preserve the existing seller UI, normal seller/buyer authentication, rotating refresh sessions, account records and uncommitted Phase 7B work. No password-only admin session, client assurance flags, shared credentials, real seller verification, emergency bypass or automatic enrollment. No AWS, production changes, live email/GST/UPI, new dependencies or commit/push. Stop after Phase 7C.

## Approaches

1. **Recommended: existing backend/session system plus the installed cryptography TOTP and AES-GCM implementations.** This fits the existing FastAPI/PostgreSQL/Argon2id architecture without new infrastructure. Replay, lifecycle and throttling controls must be integrated and tested explicitly.
2. External managed identity provider: useful as a later architecture choice, but adds provider procurement, deployment configuration and migration outside this phase. It would not remove the need to integrate local authorization and review assurance.

The proposed choice is approach 1. Library reference: https://cryptography.io/en/latest/hazmat/primitives/twofactor/ . TOTP generation/verification comes from the library, not a handwritten cryptographic algorithm.

## Enrollment and trusted bootstrap

A correct admin password yields only an opaque, purpose-bound, 256-bit pre-MFA challenge, with a maximum five-minute lifetime. It does not create a normal access token, refresh cookie or privileged session. Unenrolled administrators remain unable to call admin APIs.

First enrollment needs an independent operator authorization. The proposed trust ceremony is an offline command run by an authorized deployment operator: the administrator supplies the exact fresh enrollment challenge through an approved out-of-band identity check; the operator enters it through a hidden prompt, verifies the intended existing administrator account and records a non-sensitive authorization reference. Authorization is bound to that exact challenge, account, current password binding and expiry. Merely adding an email to an allowlist or knowing the password never authorizes enrollment. The command does not create/promote users, grant MFA assurance or print credentials. No real bootstrap authorization will be run as part of implementation.

After the operator grants the challenge, the browser can start enrollment once. The server generates a random 256-bit TOTP secret and encrypts it immediately with AES-256-GCM and a random 96-bit nonce. Authenticated context binds ciphertext to the account and credential generation; key ID supports rotation. The setup URI/manual secret is returned only by the enrollment response; normal APIs never return it. The existing local qrcode-generator package renders a QR in browser memory; no external request, localStorage, sessionStorage, URL parameter or telemetry contains the URI, secret, challenge, OTP or recovery codes. Leaving or completing enrollment removes the setup display.

Enrollment completes only after a valid six-digit TOTP confirmation. TOTP uses SHA-1, a 30-second step and at most one adjacent step in either direction for authenticator compatibility. The accepted step is persisted atomically under the account/credential lock so it cannot be reused for another challenge, including concurrent requests. Enrollment and bootstrap authorizations are single-use. Pending enrollment expires; restarting requires a fresh password challenge and operator authorization.

## Challenges, throttling and sessions

Challenge tokens are stored only as SHA-256 digests, with account, purpose, primary-authentication time, password binding, expiry, attempts, consumed time and optional current-session binding. Challenge tokens are bearer credentials kept only in component memory and POST bodies. Verification locks account first, then challenge and credential/recovery rows in a consistent order. Role, activation, invitation policy, purpose, expiry and password binding are rechecked after locks.

Use at most five attempts per challenge, plus durable account and request-source windows in the existing RequestQuota infrastructure. Limits apply in all environments and remain committed when the authentication request fails. Error responses must commit challenge attempt/consumption counters; they must not throw an exception that rolls them back. Generating fresh challenges cannot reset the account window. No values or private request bodies are logged.

On successful MFA, create the existing rotating refresh-session family with server-side primary_authenticated_at, mfa_verified_at, authentication method and credential-generation binding. JWT claims do not establish assurance. All existing admin tokens/refresh families without this state are denied, regardless of token age. Refresh rotates the digest credential without increasing MFA freshness. Administrator sessions remain capped at the existing 15-minute lifetime. Sensitive business/GST review and password/MFA changes require primary authentication and MFA within five minutes. A session-bound reauthentication challenge verifies the current password and a fresh unused TOTP when assurance becomes stale; it cannot upgrade another session.

All admin routes require valid active account, matching stored ADMIN role, valid session, configured encryption keys, active MFA credential and matching credential generation. Phase 7B admission and object ownership remain independent requirements. Seller/creative navigation cannot change any of these facts.

## Recovery and reset

Enrollment returns ten independently random 128-bit recovery codes once, after confirmation. Store only purpose/account/generation-bound secure hashes; high-entropy codes do not need a low-entropy password KDF. Each recovery code is consumed under the same user/credential lock and a unique row update, so concurrent reuse has one winner.

Recovery-code login still requires a fresh correct password challenge. It yields a restricted account-recovery session, not business-review authority. It permits replacing the lost authenticator through a session-bound enrollment and valid new TOTP confirmation. Completing replacement revokes every old session/challenge and invalidates all old recovery codes; new codes are displayed once. Recovery events are audited. Existing email password recovery remains disabled and cannot reset/remove MFA. Support personnel cannot retrieve passwords, secrets or codes.

Lost authenticator and all recovery codes require an offline, identity-verified operator reset with an authorization reference. Reset revokes all sessions/challenges, invalidates the authenticator and recovery hashes, records an audit event and leaves the account locked out pending a new separately authorized enrollment ceremony. There is no HTTP support override or password-only access period. Operators must follow documented dual-control identity verification; application code cannot establish organizational trust in a shell operator.

## Password change and suspension

An authenticated password-change API verifies the current password, applies the existing 8-128-character policy and Argon2id hashing, and uses always-durable rate limits. Administrators additionally require recent primary/MFA assurance from an authenticator session; recovery-only sessions cannot change the password. The operation serializes on the user row, revokes other sessions and pending recovery/MFA challenges, replaces the current session safely and audits identifiers/action only. The old access token and all old refresh tokens become unusable.

Account suspension revokes session families and invalidates pending challenges; active-account rechecks additionally deny existing tokens immediately. Existing password-recovery resets revoke sessions while retaining mandatory MFA enrollment. Tests cover role changes, password changes, suspension and reset racing with challenge completion.

## Phase 7B integration

Replace the unconditional unavailable business-review dependency only with a trusted authority derived from the current stored session and freshly verified MFA state. Missing/invalid configuration, stale assurance, recovery-only sessions or an inactive/mismatched credential generation continue to fail closed. BusinessReviewService retains transition/version/reason/self-review checks and append-only audit. Manual GST review uses the same privileged assurance but never claims LIVE registry verification. No real approval or identity verification will be performed during development.

## Schema and key management

Create only the next sequential migration, 0022. Add credential, challenge, recovery-code and security-audit persistence plus nullable assurance columns on existing sessions. Existing admins receive no credential or default MFA timestamps. Add purpose/method/state/attempt bounds, unique digests, user/generation relationships and expiry/query indexes. Never rewrite 0021 or older migrations.

MFA uses a separate externally supplied key ring and active key ID, represented as secret settings. Missing keys disable admin authentication/review while leaving seller authentication available; malformed configured keys fail validation. Do not generate or commit real keys automatically. Keep old decryption keys during staged rotation, re-encrypt credentials in a guarded offline transaction and remove old keys only after verification/backups/rollback retention. Document production secret injection and operator permissions without accessing AWS.

Before local migration: stop only the specifically owned local server pair if required; create a timestamped custom backup outside Git; verify checksum and archive list; perform a full isolated restore and 0021-to-0022 rehearsal; compare all original columns and sequences; then apply under identity checks, locks and one outer transaction. Existing records must remain unchanged except explicitly necessary session revocation during later synthetic tests. No local real administrator enrollment is authorized.

## Minimal UI

Keep existing seller pages intact. Add admin challenge/enrollment/recovery screens and a small authenticated password-change page using the current visual components. Sensitive data lives only in component memory; clear on success, cancellation, logout and account change. Sensitive API responses remain no-store; configure authentication HTML routes as no-store in repository templates. No admin dashboard redesign. Errors use bounded public messages, never arbitrary server exceptions.

## Verification and release integrity

Focused RED/GREEN tests cover every mandatory case in the owner's attachment, plus concurrent challenge issuance/reset/password-change races, expired operator grants, stale assurance after refresh and recovery-session review denial. Use synthetic identities and isolated PostgreSQL; do not put secrets, QR contents, passwords, OTPs or recovery codes in report output. Test standard RFC TOTP vectors through the installed library. Focused frontend tests verify challenge/enrollment/recovery/password flows and no browser persistence. Preserve Phase 7B tests; intentionally update synthetic admin fixtures where mandatory MFA changes their expected assurance.

Run TypeScript and exactly one stable production build. Invoke the build through a subprocess wrapper that combines warning stderr into a captured file and records the actual native exit code; the previous PowerShell warning translation must not decide release success. Verify generated artifacts and checksums. Use synthetic localhost authentication without modifying real accounts; when local keys/bootstrap are absent, verify actual localhost denies admin password-only access and use a guarded isolated test app for full synthetic enrollment/login.

The final Phase 7C report must include all 14 requested sections, precise test/skip/failure results, backup/restore proof, changed files, remaining operational/security gaps, required deployment configuration, elapsed wall time and separate local/production GO/NO-GO assessments. No production-readiness claim follows from local test success alone.

## Owner decision

Owner response: "Approve and implement (Recommended)". This explicitly includes exact-challenge offline bootstrap and recovery sessions restricted to authenticator replacement. Operational identity verification remains a deployment responsibility.
