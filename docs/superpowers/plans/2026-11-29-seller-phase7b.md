# Seller Phase 7B Implementation Plan

Goal: implement the owner's Phase 7B specification while retaining existing data and approved UI.

Architecture: centralized environment-controlled admission and marketplace boundary;
review columns on SellerBusiness, optimistic versions and an append-only event table;
shared publication/new-business guards. HTTP review mutations remain unavailable
until a real server-verified MFA authority exists in Phase 7C. Legacy identity and
GST verification are never assigned by business approval.

The owner's detailed Phase 7B attachment is the approved specification. Continue
on the expressly named existing feature branch; no commits, worktree switch,
dependency installation, AWS access or production changes.

- [x] Admission: red tests for invited sellers/admins, denied buyers/non-invitees,
  existing tokens/refresh, public endpoints, new transactions and normal mode;
  implement shared policy and fail-closed settings, then green tests.
- [x] Review: red isolated PostgreSQL tests for lifecycle, ownership, mass assignment,
  unavailable MFA, stale versions, immutable events, rollback, preservation and
  publication gates; add sequential 0021 migration and service/routes, then green.
- [x] Integrate publication checks into products/services/properties/discovery and
  new transactions while preserving historical fulfillment and resolution.
- [x] Add only status/reason/resubmission and policy information to existing seller
  UI; correct route-specific raw-photo Nginx limit; focused frontend tests.
- [x] Run focused compatibility/security/PostgreSQL checks, TypeScript and one
  stable production build. Review the full diff and fix material findings.
- [x] Assess guarded local backup/restore/migration prerequisites before any local
  DB write. Record actual actions, omissions and localhost readiness.
- [x] Save docs/SELLER_PHASE7B_2026-11-29.md with all 14 requested report items.

Review focus: mode changes with existing sessions; rejected/suspended resubmission;
approved profile edits and stale reviewers; all public discovery variants;
unapproved sellers' historical customer obligations. No client-supplied MFA flag,
verification value or environment switch can enable privileged review mutations.

Progress/evidence: .superpowers/phase7b/ (ignored); baseline recorded before edits.

Final focused results, caveats and operational NO-GO are recorded in docs/SELLER_PHASE7B_2026-11-29.md.
