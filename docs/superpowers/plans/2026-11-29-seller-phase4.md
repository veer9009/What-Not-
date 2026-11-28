# Seller Phase 4 implementation plan

Goal: Continue the approved working tree, prioritizing owner-reported corrections, private account information and safe reuse of existing workflows. No commits, production access, mail, paid integrations or sensitive document collection.

Architecture: Reuse SellerBusinessContext and media APIs; keep public user contracts unchanged. Add authenticated seller-only account details. Keep onboarding for incomplete profiles and render existing validated fields together for submitted profiles. Use local IndexedDB for wallpaper. New persistent platform feedback requires its own additive table and guarded migration; never store it in customer reviews or logs.

- [ ] A: Add private account endpoint/component; overview media controls with preview/confirmation; reuse editor for profile management; targeted shared CSS, exact root navigation matching, seller pagination, payment spacing. Test ownership, truthful status, media errors and existing onboarding.
- [ ] B: Inspect supported security/document infrastructure; do not collect documents without an approved retention/reviewer policy. Add missing GST state-code validation on both tiers. Verify local images using synthetic accounts only and focused security/inventory tests; preserve recovery safeguards.
- [ ] C: Add platform feedback if safely migratable, local wallpaper, actual-record checklist and incremental form reliability. Test privacy, isolation, persistence and validation. Respect all migration safety gates before any database operation.
- [ ] D: Reuse existing support/pause/export contracts where safe. Defer backend-enforced closure requiring checkout changes and unsupported support architecture. Export only contract-supported period data, with formula injection protection.
- [ ] E: Focused frontend/backend checks, TypeScript once, Vite production build once, local health/readiness and screenshots at 1440/390/320. Report actual results and every partial/deferred requirement in docs/SELLER_UI_PHASE4_2026-11-29.md. Keep servers running and preserve all prior files.

Review focus: stale media/signature failures, save errors retaining data, private account fields never entering public responses, exact Notifications active state, local wallpaper per-account isolation, feedback ownership/rate limits, no invented verification/financial data. Follow the owner's explicit instruction to execute without routine intermediate approvals.

Execution stopped after Phase 4. Safe implementation and verification results, including partial/blocked/deferred items, are recorded in docs/SELLER_UI_PHASE4_2026-11-29.md.
