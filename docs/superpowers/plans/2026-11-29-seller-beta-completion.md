# Seller beta completion implementation plan

> Execute inline using executing-plans, test-driven-development and verification-before-completion. One final independent integrated reviewer; no implementation agents.

**Goal:** close mandatory beta gaps and prepare a truthful deployable candidate/backup.
**Architecture:** extend existing business JSON and booking/audit contracts; reuse central commerce authorization, locking, UI panels and guarded test harness.
**Stack:** existing FastAPI/SQLAlchemy/PostgreSQL/React/TypeScript, no dependencies.
**Spec:** docs/superpowers/specs/2026-11-29-seller-beta-completion-design.md

## Global constraints
Preserve approved seller design, all original34 hashes, uncommitted7B/C/D, real.env, production databases, disabled real documents/liveUPI/GST/recovery. Seller-only invite beta must be explicitly configured before release; no AWS/deployment. Use synthetic schemas and browser accounts. Continue successful gates automatically per overnight authorization.

## Review focus
Paused sellers cannot transact via direct API/public-discovery alternates; existing obligations remain available. Profile edits/admin approval cannot clear pause. Unpause cannot revive suspended accounts or bypass review. Concurrent reschedules/availability changes have one valid non-overlapping outcome; stale key replay cannot overwrite newer schedules. Reports distinguish current local evidence from prior/production unknowns; backup excludes secrets/private objects.

### Task1: business pause
- [ ] RED owned lifecycle, central SQL+imperative denial, draft/profile preservation, historical order preservation, stale-version and suspended/unapproved reactivation tests in persistence/test_seller_phase7e.py.
- [ ] Implement BusinessService.set_paused(actor,paused,expected_version,sid), strict PauseInput, PUT /sellers/me/business/state. Return top-level paused/commercial actions. Preserve server-owned flag during save. Add central predicates. UI panel uses expected review version and real context reload.
- [ ] Focused PostgreSQL/API and component tests GREEN with native captured statuses.

### Task2: booking rescheduling
- [ ] RED owned accepted-engagement reschedule, stale start/end, replay, cancellation history, conflict/working-hours/completion/cross-seller denial and concurrent updates.
- [ ] Strict BookingRescheduleInput; PUT /sellers/me/business/bookings/{id}; lock existing business/engagement/booking; validate conflicts excluding itself and persist audited old/new windows. Extend existing availability API/panel; no buyer transaction enablement.
- [ ] Focused persistence and UI GREEN; full requirement matrix Phase7E report with deferrals/limits.

### Task3: final security and regression
- [ ] Reuse7B/C/D reviews, perform final integrated independent source review; resolve critical/high with RED→GREEN.
- [ ] Capture one final all-tests guarded backend/PostgreSQL runner, complete frontend suite (bounded workers/timeouts), TypeScript, deployment tests and final production build. Fix actual failures and rerun affected gates as required; retain skipped/failed evidence.
- [ ] Dependency consistency/advisory checks, available static/secret/history scanning and config review; report network/staleness limits without broad upgrades. Browser final critical affected seller journeys using isolated data; no physical-device claim. Write Phase7F report with exact counts/findings/blockers.

### Task4: readiness, backup and report
- [ ] Phase7G manual EC2 checklist/runbook, exact final candidate,0023 migration/backup/media/private-storage/key/scanner/TLS/invite/MFA/rollback gates. No AWS or deployment.
- [ ] Verify preservation and secret-safe explicit staging; commit only intended source/docs, push authorized feature backup and verify remote SHA; document any approval/network blocker. Keep original excluded untracked files.
- [ ] Consolidated report with local/production GO/NO-GO and exact unfinished next steps, never certify production from local tests.
