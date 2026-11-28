# Seller module implementation checklist

Scope: owner approval supplied in the 28 November attachment; baseline 3a79b6f,
branch feature/seller-dashboard-20261128, database baseline 0015.

Implementation is sequential in the requested checkout. No commits, deployment,
live database migrations, payment enablement or email delivery. Preserve all 24
original untracked files. New database/write tests use synthetic isolated data.

## Plan and validation gates

Final checkpoint: see `SELLER_FINAL_REPORT_2026-11-28.md` for requirement-level
statuses, exact file manifest, blockers and final results. The checklist records
implementation scope, not an assertion of complete production acceptance.

- [x] 1. Dedicated seller navigation/pages and concise overview; navigation tests.
- [x] 2. Persisted five-step onboarding and capability-compatible business profile;
  validation, resume and ownership tests.
- [x] 3. Product/service management with legacy-compatible categories and custom
  descriptions; reproduce upload issues before changing upload behavior.
- [x] 4. Owned business media, optional GST adapter and 1–50 km reach; no simulated
  verification or automatic national shipping. Boundary and eligibility tests.
- [x] 5. All-record IST order statistics, booking/availability support where safe;
  retain existing service workflows if scheduling is incomplete.
- [x] 6. One Payments entry with overview/history/settings and truthful decimal
  aggregates; preserve old settings URL and disabled UPI.
- [x] 7. Seller reviews page and genuine completed-transaction aggregates; no buyer
  review UI changes.
- [x] 8. Notifications and existing private service correspondence; no fake chat.
- [x] 9. Additive migrations after 0015 and isolation/security verification.
- [ ] 10. Focused regression tests, TypeScript/build, local browser checks where
  available, final changed-file and limitation report.

## Architecture

Extend existing React/FastAPI/SQLAlchemy services. Preserve legacy seller routes,
buyer service domains, authentication and moderation. Store new business settings
in a separate user-owned business record so legacy service-only sellers need no
product shop. Default legacy capabilities to both; explicit onboarding selection
must not remove existing listing access. Add endpoints under /sellers/me/business.
Additive schemas must preserve existing categories and records.

## Review focus

Cross-seller reads/writes; old rows/categories; expired signed images and partial
uploads; stale GST responses and unavailable providers; aggregate pagination and
IST date boundaries; shipping versus visibility; historical queued mail.

## Progress and decisions

- Baseline confirmed; 24 original untracked files present and tracked tree clean.
- Ruling: work in the explicitly requested feature checkout; no worktree, installs,
  commits or intermediate approvals. Owner explicitly authorized inline execution.
- Live local database remains at 0015 until a separately authorized migration.
  Updated code requiring the new migration must show an actionable unavailable
  state rather than implying setup has been applied.

### Implementation checkpoint

- Phases 1–4: dedicated routes/navigation, persisted capabilities and five-step
  onboarding, legacy-compatible categories, archival deletion, unified seller
  service management, business media, optional GST adapter and reach implemented.
- Phase 5: all-record IST order statistics, working hours, blocked dates, available
  slots, scheduling accepted engagements and cancellation implemented. New booking
  requests with accept/decline states remain outside the existing RFQ lifecycle.
- Phase 6: Payments overview/history/settings tabs and decimal account/period
  collection totals implemented. Refund accounting intentionally remains unsupported
  and labelled; service earnings are not combined with product collections.
- Phase 7: combined seller reviews, real average/count, authenticated completed
  product-transaction review API implemented. Buyer submission UI unchanged.
- Phase 8: existing recipient-scoped notifications preserved; Messages reuses private
  enquiries/quotes. General chat is not implemented or simulated.
- Phase 9: migrations 0016–0019 prepared and exercised only in generated test schemas.
- Phase 10: in progress. Guarded PostgreSQL focused run: 98 passed, including
  concurrent booking overlap protection and existing image/payment/service tests.
  New seller frontend behavior tests: 5 passed. TypeScript passes.
- First PostgreSQL run: 94 passed / 1 failed because an old authorization test
  expected radius 4 to be invalid. Updated that boundary to 51; later run passes.
- Initial frontend checks exposed old navigation/category expectations and a history
  test opening the new overview tab. Updating tests to the requested destinations;
  no timeouts were increased. Final results will be recorded separately.
- Live GST credentials/provider integration are external dependencies. Test results
  cannot authorize genuine GST verification or national eligibility.
- Recovery stays disabled; no queued email is sent. Real prepaid UPI stays disabled.

### Final validation checkpoint

- Guarded PostgreSQL tests: 99 passed.
- Backend unit/contracts/security/privacy: 205 passed in two focused batches.
- Frontend seller/buyer/admin checks: 103 passed across 16 targeted files, after
  correcting verified integration failures. TypeScript and production build pass.
- Browser screenshots/layout acceptance blocked by headless Edge startup/debugger
  availability. No screenshot success claimed. Local test servers stopped and
  their owned synthetic schema cleaned with database identity/ownership checks.
- All 24 original untracked files remain untracked. No staging, commit, deployment
  or original application database migration. Complete requirement statuses and
  remaining work are in the final report.
