# Phase 7C: administrator MFA and account security

Verified locally on 29 November 2026. Local verification passed with the review and operational limitations below; production remains NO-GO.

## 1. Implemented MFA architecture

Existing cryptography TOTP (RFC 6238, SHA-1, six digits, 30 seconds, bounded ±1 step) and AES-256-GCM; no new dependencies or custom primitive. Secrets contain 32 random bytes. Ciphertext binds account and credential generation; dedicated externally managed keys are separate from JWT/recovery keys. Account-first PostgreSQL locking and stored last accepted step prevent concurrent OTP replay. Wrong material under a retained key identifier fails closed.

Opaque challenge digests bind account, password hash, purpose, generation and optionally session. Lifetime is five minutes with five verification attempts. Durable independent quotas survive request rollback: per-action source 100/900 seconds, account issuance 20/900 seconds, other actions 10/900 seconds.

## 2. Enrollment and recovery security

A valid admin password returns only a challenge. Independent operator authorization must name that exact fresh challenge and intended existing active administrator. No first-login takeover, default enrollment, account creation/promotion or token issuance by the operator tool. QR generation is local; manual setup instructions are available only during enrollment. A valid TOTP confirms enrollment.

Ten random 128-bit recovery codes appear once; storage contains only account/generation/purpose-bound hashes. Recovery needs fresh password authentication, consumes the code atomically, revokes old families and returns only an opaque authenticator-replacement ticket. It retains the original authentication deadline and cannot access review APIs. New TOTP confirmation rotates credential generation and all recovery codes before normal access. Concurrent recovery reuse has exactly one winner.

## 3. Admin session enforcement

Every admin request, including `/auth/me`, requires stored active account/family, unexpired and unrevoked session, TOTP method, primary/MFA times, matching active credential generation and usable encryption configuration. Claims/headers cannot grant assurance; old password-only families and role switching fail. Refresh rotation preserves original assurance times. Sensitive actions require both password and TOTP authentication within five minutes. Reauthentication is session-bound and replaces only that family.

Reset, recovery, password change and suspension revoke relevant families/challenges. Seller suspension also revokes families so reactivation cannot restore them. UI cancel/unmount tracks issued sessions until AuthContext accepts completion, clears abandoned bearer state and attempts server logout. Server logout cannot be confirmed during a network failure; reconnect and sign out or request operator revocation. Sensitive values remain in memory, never browser storage or URL parameters. API no-store and Nginx sensitive-page mappings are implemented; live Nginx was not tested.

## 4. Phase 7B review integration and security review

Business review and manual GST review require active authorized admin, genuine current stored MFA and recent primary/TOTP authentication. Assurance is rechecked after party locks, preventing reset/suspension while waiting from retaining authority. State transitions, no self-approval, audit rules and genuine LIVE GST requirements remain. No real identity or business was verified. Seller-only admission and separate admin invitations remain enforced.

Worker reports were recovered from the existing agents and actual source; the UI worker had landed its changes before a usage-limit error, and root independently validated them. Ignored `recovered-worker-reports.md` preserves the recovered assessment.

The independent reviewer initially delivered two Important findings: stale GST assurance after lock waits, and normal OTP UI cancel/unmount retaining sessions. Both were reproduced by RED tests and fixed with GREEN tests. Its original review was interrupted by usage limits; the same reviewer resumed and completed the source assessment. It then identified one Minor edge: bearer refresh could change the token string used to identify an unaccepted session and skip abandonment logout. A regression reproduced that refreshed token remaining after unmount. The fix tracks the authentication operation generation across refresh, checks ownership before invalidation, clears it on accepted handoff, and protects another operation from stale cleanup. The reviewer inspected this correction and reports **no outstanding Critical, Important or Minor finding within review scope**. Additional verified fixes covered wrong key material, extended recovery deadlines, SQL NULL partial assurance and same-admin reauthentication page remount.

Review limits: read-only source/test-evidence assessment, no independent repeat of test suites, backup restoration, browser runs or artifact hashing; no production/physical-authenticator acceptance. Unrelated Phase 7B functionality was not re-audited. This is a completed source review, not a production security audit.
Recovered design, UI and security worker status is recorded in ignored `.superpowers/phase7c/recovered-worker-reports.md`. The UI worker's edits landed before its usage-limit error and were validated by the root agent; its interrupted turn was not falsely counted as successful completion.

## 5. Password change

Authenticated change verifies current password, existing 8–128-character policy and durable quotas; admin additionally requires recent MFA. Argon2id is retained. Old current/other families and pending reset/MFA proofs are revoked, queued recovery delivery invalidated, and a replacement family issued. True admin assurance times are copied rather than refreshed without TOTP. Events contain no passwords. `/account/security` exposes password change and reauthentication. Email recovery delivery remains disabled; it is not certified operational.

## 6. Database migration and backup evidence

Additive migration `0022_admin_mfa.py` follows untouched `0021`: three MFA tables, constraints/indexes and nullable session assurance fields. Explicit non-null method checks reject partial assurance despite SQL NULL semantics. Existing accounts receive no credential or assurance. Downgrade explicitly refuses destructive reversal.

Final backup: `C:/Users/DELL/WhatNot-Local-Backups/seller-phase7c-20261129T120135Z/whatnot_app_dev_before_0022.dump`; adjacent `verification.json` records SHA-256, readable archive, actual isolated restore, 0021→0022 rehearsal and record/sequence fingerprints. Native exit 0. Thirty-six original tables were preserved: 12 users, 5 sellers, 2 businesses, 7 products, 5 orders, 5 order items, 44 auth sessions, 96 refresh tokens, and all other records. Temporary PostgreSQL used another port. An earlier rehearsal became stale after a constraint fix and was not used for apply.

Actual local application database `whatnot_app_dev` was verified at 0021 on resume, then migrated to **0022** only after test/build/browser and backup gates. The apply command used the final verification JSON, checked backup and migration hashes, locked original tables, compared original records and sequences before/after inside one transaction, and returned native exit 0. No credential or verified family was created. Post-start read-only checks again matched every original fingerprint and sequence. Evidence: `local-migration-final.log`, `localhost.json` and external verification JSON. Backup SHA-256: `ed9d00e87b55ed98299fc4d4c1892723fc3e867568b040d71827b496f8211054`; migration SHA-256: `732d4ca1272f7053c84a1bb5428851d5444848ea12307b590f212ae62e477b92`.

## 7. Changed files and preserved work

Branch `feature/seller-dashboard-20261128`; HEAD `0760434b9d0afa560325ffa830f6af7356979982`, unchanged. Original 34 untracked files retain their hashes. Of 88 Phase 7C baseline files, 74 remain identical and 14 contain intentional integration changes; none are missing. Migration 0021 remains identical. No reset, clean, stash, commit or push.

New product files: `backend/alembic/versions/0022_admin_mfa.py`, `backend/app/models/admin_mfa.py`, `backend/app/schemas/admin_mfa.py`, `backend/app/services/admin_mfa.py`, `backend/app/services/password_change.py`, `backend/app/api/routes/mfa_auth.py`, `scripts/admin_mfa_operator.py`, `scripts/seller_phase7c_database.py`, `src/pages/AdminMfa.tsx`, `src/pages/PasswordChangePage.tsx`. Integration updates auth/config/models/schema/dependencies/recovery/review/admin/users, frontend auth/context/login/navigation/App, Nginx and environment template. Focused tests and runner selectors were added. Phase 7B changes remain present. Design and plan are under `docs/superpowers/`.

## 8. Tests and actual results

Evidence is retained under ignored `.superpowers/phase7c/` unless stated otherwise.

| Check | Actual result | Evidence |
| --- | --- | --- |
| MFA/PostgreSQL/migration/actual loopback HTTP | 29 passed, 79.46 seconds, native exit 0 | `backend-resumed.log` |
| Seller suspension/reactivation regression | RED reproduced; targeted GREEN 1 passed, 29 deselected, native exit 0 | `suspension-red.log`, `suspension-green.log` |
| Auth/session/recovery/authorization/Phase 7B compatibility | 184 passed, 2 failed; two old positive fixtures corrected; only those rerun: 2 passed, 184 deselected, native exit 0 | `compatibility-final.log`, `compatibility-corrections.log` |
| Frontend selection | Seven files, 53 passed, 30.61 seconds, native exit 0 | `frontend-final.log` |
| Reauthentication UI regression | RED 0→1 session-key change reproduced; affected two files GREEN, 14 passed, 18.23 seconds, native exit 0 | `reauth-ui-red.log`, `reauth-ui-green.log` |
| Review refresh/abandonment regression | RED reproduced retained refreshed bearer; final affected four-file selection 30 passed, 41.90 seconds, native test-child exit 0; outer Python wrapper later exited -1073741819 | `refresh-abandon-red.log`, `mfa-ui-final-review.log` |
| TypeScript | Initial and both post-correction validations passed, native exit 0 | `typescript-final.log`, `typescript-final-correction.log`, `typescript-reviewed.log` |
| Build | Final reviewed build passed, native exit 0; 39 artifacts hashed | `production-build-reviewed.log`, `final-integrity.json` |
| Backup/restore/rehearsal | Passed, native exit 0 | `backup-final.log`, external verification JSON |
| Actual Chrome with real isolated API | Final reviewed artifact: 12 admin checks passed, native exit 0; separate targeted seller/buyer/storage selection: 3 passed, native exit 0; isolated cleanups passed | `browser-results.json`, `browser-admin-reviewed.log`, `browser-seller-final.json`, `browser-seller-final.log` |
| Preservation/whitespace | 34/34 originals unchanged, no baseline files missing; git diff --check exit 0 | `original-integrity.json`, `final-integrity.json` |

Thirty distinct focused backend checks and 186 compatibility checks are aggregate final-plus-targeted-correction evidence, not an invented all-green rerun. Frontend evidence covers 56 distinct checks: 53 initial, one reauthentication regression, and two refresh/ownership regressions; affected selections overlap the earlier suite. Concurrency tests use separate PostgreSQL sessions and require one winner for OTP/recovery code reuse. Cases cover invalid/expired/replayed/account-bound challenges, durable rollback limits, reset/password/suspension revocation, stale refresh, forged/old sessions, key rotation/removal/wrong material, eligible synthetic review, seller auth and seller-only restrictions. Actual loopback HTTP uses Uvicorn and an isolated schema, not mocked responses.

Chrome tested the production artifact with real HTTP/API calls and Secure refresh cookies on loopback. The final reviewed artifact passed a complete 12-check admin selection after the refresh/abandonment correction. Checks: password-only challenge; unauthorized enrollment denial; local QR/no browser storage; valid enrollment; cookie restoration after reload; authenticated password change; old-password denial; replacement-only recovery; replacement code rotation; recovery-code replay denial; ordinary TOTP login; session-bound reauthentication. Seller sign-in and the public backend seller-only policy, existing buyer denial (403), and empty browser storage passed in the separate targeted selection before that admin-only correction; seller product behavior was unchanged by the correction. No real accounts were used. An earlier run exited 1 at a seller banner assertion after its 12 admin checks; that banner requires a business profile absent from this fixture. The targeted seller run verified the actual policy endpoint instead. These 15 checks are aggregate evidence from two green selections, not a claimed single end-to-end run. Temporary schemas were cleaned and test-database public snapshots preserved. The final admin fixture used ports 18000/15173, leaving restored real localhost 8000/5173 untouched. No screenshots or secret-bearing page dumps were saved. The delayed-refresh abandonment edge itself was tested with real client refresh plus component unmount in Vitest, not by waiting 14½ minutes in Chrome.

Earlier failures are retained: initial RED suite, recovery ticket invalidation, malformed synthetic key fixture, isolated connection timeout, SQL NULL assurance, wrong-key fail-open, extended recovery deadline, review lock race and UI cancellation. Browser attempts had cold-start/navigation/timing failures and exposed the reauthentication feedback defect, now fixed without resetting page state for same-admin completion. A five-second regression timeout was followed by a longer targeted run reproducing the actual 0→1 session-key failure. Full expensive regression suites were not repeated. Sixty-five changed/untracked Python sources compile in memory, without executing them; patch whitespace validation passed.

The previously declined loopback command was rejected during automatic review because the Codex usage limit interrupted that session; it did not execute. On explicit user resume, the normal reviewed execution path succeeded. The isolated loopback test was then written and passed in the 29-test suite. No automatic-review or sandbox restriction was bypassed. Other Windows host/runtime anomalies (including access-denied inspection and occasional native `-1073741819` inspection exits) were not counted as passed checks; test/build child exit codes and persisted reports were inspected separately.

## 9. Build-wrapper anomaly

Phase 7B PowerShell stderr redirection raised NativeCommandError without capturing the child exit. Phase 7C uses Python subprocess with combined UTF-8 output and captures native exit. Three build invocations occurred, all native exit 0: initial candidate 6.01 seconds; post-browser reauthentication correction 9.48 seconds; final reviewed cancellation correction **25.06 seconds**. The extra two were necessary because actual browser testing and resumed independent review found source defects after earlier candidates; they were not unchanged-source repetitions. The third is the stable final artifact. The >500 kB chunk warning and plugin timing advisory remain performance concerns, not native build failures. Final JS: `dist/assets/index-BoyMtGpT.js`, 674.94 kB (194.50 kB gzip); CSS: `dist/assets/index-B_yEDD6s.css`, 167.28 kB (30.58 kB gzip). All 39 final artifacts have sizes/SHA-256 in `final-integrity.json`. No warning suppression or dependency change was used.

## 10. Remaining security gaps

Completed independent source review has no outstanding reported finding; its scope limits are stated above. Production secret injection/custody, operator identity checks/dual control, least-privilege DB grants, TLS/proxy headers, live Nginx validation, clock synchronization, alerts and encrypted backup operations need separate deployment evidence. Application audit constraints do not protect against DB-owner privileges. Local MFA keys remain absent and real administrator access fails closed; no real enrollment ceremony occurred. No production/AWS checks were attempted.

## 11. Functional gaps and skipped checks

Email delivery, live GST/UPI and identity-document collection were not enabled/tested. Real phone QR scan, mobile-device acceptance, production TLS/browser acceptance, live nginx -t and deployment checks were skipped. No new full admin dashboard, buyer redesign or Phase 7D work. Actual local seller-only mode remains OFF; isolated tests enable it explicitly. Updated localhost is restored at `http://127.0.0.1:5173` with backend `http://127.0.0.1:8000`. `/api/v1/health`, `/ready` (schema 0022), `/auth/policy` and frontend `/seller` returned 200; anonymous `/admin/users` returned 401. Missing MFA configuration was confirmed locally and fail-closed password behavior was verified with isolated synthetic credentials; no real admin password was used. External providers are disabled. Process identifiers/commands and logs are retained in `processes.json` and `*-localhost.log`. Read-only HTTP readiness on the actual app is distinct from the full Chrome flows on the isolated fixture.

## 12. Required deployment configuration and procedures

Inject `WHAT_NOT_MFA_ACTIVE_KEY` and `WHAT_NOT_MFA_ENCRYPTION_KEYS` together: a JSON map from identifier to base64 random 32-byte AES key. Use dedicated externally managed secret injection, distinct from JWT/recovery material; never commit keys. Missing keys deny admin access; malformed/partial/reused configured material fails startup. Actual `.env` is unchanged. A seller-only pilot also requires explicit `WHAT_NOT_SELLER_ONLY_BETA_ENABLED=true`, invited seller `WHAT_NOT_BETA_ALLOWED_EMAILS` and separately authorized `WHAT_NOT_SELLER_BETA_ADMIN_EMAILS`. No implicit activation.

Bootstrap: existing admin signs in with fresh password, independent operator verifies identity/authority and database/user/reference, then runs `backend/.venv/Scripts/python.exe scripts/admin_mfa_operator.py authorize-enrollment --database-name <confirmed-database> --user-id <existing-admin-id> --reference <non-sensitive-authorization-reference>`. Enter the exact fresh challenge at the hidden prompt, never arguments/logs. Admin starts local QR/manual setup, confirms TOTP and stores once-only codes. Operator approval cannot replace TOTP confirmation.

Recovery: fresh password plus one unused code permits only replacement, followed by new TOTP confirmation and new codes. Lost authenticator and codes requires independent operator identity/authorization checks and guarded `reset` with explicit database/user/reference; all proofs/families are revoked and a new bootstrap ceremony is required. `suspend` also requires explicit identity/reference and revokes families. No real operator mutation was executed.

Rotation: inject new random key alongside retained old keys, select its new identifier active, run restricted `rotate-keys --database-name <confirmed-database>`, verify re-encryption and backups, then retire old keys from application injection only when no required ciphertext remains. Credential and pending material are reencrypted under account locks without granting assurance. Retain controlled decryption-key custody for historical backups. Never replace bytes under an existing identifier. Keep clocks synchronized; another verification requires an unused TOTP step.

## 13. Actual elapsed time

Baseline was recorded at approximately 13:39 IST, 29 November. A usage-limit interruption occurred during review/validation; resumed test evidence finished at 17:29 IST. Final integrity, actual 0022 database revision and record/sequence verification: **18:14:21 IST**, approximately **4 hours 35 minutes** after that baseline, including the usage-limit interruption and resumed review corrections. Report finalization followed this verification. Precise active engineering/CPU time is unavailable.

## 14. GO / NO-GO

**GO for the verified local Phase 7C implementation and migrated development schema. NO-GO for production, real privileged operations or activating a seller pilot** pending operational/configuration acceptance. The completed independent source review reports no outstanding Critical, Important or Minor finding within its stated scope. Local tests and source review alone do not establish production readiness. No commit, push, deployment, production changes, live providers, real identity collection or real enrollment occurred. Phase 7C stops here; explicit approval is required before Phase 7D.
