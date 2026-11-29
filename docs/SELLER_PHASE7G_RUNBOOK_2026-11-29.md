# Seller beta manual release runbook

This is preparation only. No AWS inspection, deployment, production migration, real-document intake, provider activation or enrollment was performed. Production and seller-pilot release remain **NO-GO** until every applicable gate below is evidenced by the operator. Local tests cannot satisfy infrastructure acceptance.

Candidate baseline: feature/seller-dashboard-20261128 at 0760434b9d0afa560325ffa830f6af7356979982 plus the preserved seller changes. The final report must name a committed candidate SHA and verified remote SHA before calling the Git backup complete. Do not deploy a dirty checkout or infer a release SHA from this baseline.

## Before any EC2 action

- Obtain separate deployment authorization; this overnight continuation excludes AWS deployment.
- Read the final Phase7F results and unresolved findings. Resolve all Critical/Important security or regression failures before releasing. Reconcile the complete 55-row matrix with the accepted seller-only scope.
- Choose an immutable reviewed candidate, record SHA/build hashes and retain previous working release. Install using the repository lockfile and supported existing toolchain. Do not replace the lockfile or upgrade dependencies as part of deployment.
- Confirm actual invited seller addresses, operator identity, support contact ownership and monitoring. Configure seller-only admission explicitly in the target environment; the unchanged local .env has it OFF. Verify anonymous, existing buyer, uninvited seller and revoked sessions fail through the actual proxy, while invited active sellers retain only their permitted workspace.
- Keep live UPI, recovery delivery, email and GST disabled pending independent provider acceptance. Do not present manual GST/document approval as LIVE GST or business approval. Keep real-document intake disabled unless every document gate below is met.

## Secrets, authority and network

- Inject random production application, MFA and document keys through approved secret custody. Never copy local .env, fixture credentials, backup passwords, recovery codes or encryption keys to Git, build artifacts or shell history.
- Enroll real administrators through the documented MFA ceremony with independent operator identity checks. Verify fresh, session-bound assurance, assigned document scope, self-review denial, revocation and clock synchronization. No actual enrollment is claimed here.
- Restrict database access and runtime grants; separate migration authority. Verify append-only audit constraints, least-privilege object access and separation of public media from private evidence. Confirm private objects cannot be fetched through public media routes or bucket ACLs.
- Verify TLS, host allowlist, CORS, cookie/session behavior, proxy forwarding and rate limits on the actual host. Inspect rendered Nginx configuration: document upload route 5MiB, global limit 256KiB, sensitive pages/content no-store. A checked template is not a live Nginx test.
- Confirm logs/telemetry redact bearer tokens, documents, MFA/recovery material and personal data. Test operational alerts without contacting invented recipients.

## Database migration and recovery

Local development is already at 0023. Do not rerun a migration merely because this runbook lists it. Read the target revision and the complete Alembic chain first; never point the local helper at production.

1. Quiesce writes and maintenance for the target, verify its identity, and capture an encrypted database backup outside the application host/private object directory. Record archive checksum, exact migration file hashes, records and sequence fingerprints.
2. Perform a real isolated restore and migrate that restore to the candidate head 0023. Verify existing records/sequences and the six document tables. A readable archive alone is insufficient. Rehearse with the same database engine/extensions/grants as the target.
3. Record the rollback decision and accountable operator before applying anything. Apply only the reviewed migration chain using the separate migration role, then verify revision, constraints, record/sequence preservation and application health/readiness through the actual proxy.
4. Roll back application binaries only when schema compatibility is established. Otherwise stop writes, restore the verified pre-change database and coordinated media/private object state, and restore the matching prior application/configuration. Do not blindly downgrade or delete document history.

Existing local external archive: C:/Users/DELL/WhatNot-Local-Backups/seller-phase7d-20261129T171452Z/whatnot_app_dev_before_0023.dump. SHA-256: 2ba880c18098860f8ba27bcff72fb0d48398517d57157b8cc776d78c03f4ddb6. Its isolated restore/rehearsal and local apply were recorded previously; resumed read-only checks still match. This establishes local evidence only, not independent off-host production backup custody.

## Real-document collection gate

- Obtain approved category eligibility, purpose, notices, retention/deletion deadlines and legal-hold policy. Do not invent policy periods or collect PAN/Aadhaar/business evidence for a test.
- Provision dedicated private encrypted storage and key custody, separate from public images and database archives. Verify S3/KMS/IAM controls and versioned physical deletion behavior if using those services; none were inspected overnight.
- Install the supported antivirus service through the documented restricted local socket, update signatures, verify timeouts/errors fail closed, and rehearse quarantined uploads/rescans/crash reconciliation using synthetic data. The browser fixture's simulated ClamAV protocol is not antivirus certification.
- Exercise ownership, scoped fresh-MFA review, immutable replacement, holds, expiration and physical deletion on the deployed path. Confirm collection remains disabled when policy, scanner, keys or storage are unavailable.
- Back up encrypted private objects and public media separately from PostgreSQL. Keep required old decryption keys under controlled custody for retained backups. Rehearse restoration with tombstone/deletion suppression so deleted evidence is not resurrected.
- Run maintenance in dry-run mode first. Follow bounded cursor/offset traversal to exhaustion, including pages with zero eligible actions. Inspect non-sensitive counts and hold handling before an authorized actual run. Never execute a local-only development helper against production.

## Candidate smoke test and release decision

Use synthetic invited accounts and generated image bytes. Verify login/logout and family revocation; business review/pause/reactivation; material edits invalidating approval; publication/discovery/new-commerce denial for paused or unapproved sellers; historical obligations remaining available; accepted booking reschedule, stale replay/cancellation denial and retained history; public image persistence; disabled document picker; scoped fresh-MFA review; forbidden buyer transactions; and no sensitive browser persistence. Record real device checks separately from viewport emulation.

Check health, readiness, dependency/configuration consistency and proxy behavior after restart. Confirm monitoring, support ownership, rollback access and backup restore evidence. Only the accountable operator may mark the explicitly scoped seller pilot GO. General public commerce, financial settlement, live identity verification and provider readiness require their separate gates. Any unresolved mandatory gate means NO-GO; do not silently convert it to a completed row.
