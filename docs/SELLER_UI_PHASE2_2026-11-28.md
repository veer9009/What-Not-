# Seller UI refinement — Phase 2

Completed frontend refinement of Orders, Bookings, Availability, Payments and
Ratings and Reviews using the Phase 1 seller tokens/components. Stopped after
Phase 2. Localhost frontend and backend remain running.

Implemented:

- Orders: icon statistics, weekly/monthly/yearly/lifetime controls, labelled
  **current-page** status filters, desktop rows, mobile cards and empty states.
  Period aggregates still use the existing all-owned-orders summary endpoint.
- Bookings: correspondence/engagements and existing bookings precede the compact
  scheduling disclosure. Existing quote, scheduling and cancellation handlers
  retained; no new booking lifecycle or API introduced.
- Availability: aligned weekly controls, accessible native-checkbox toggles,
  date controls, blocked-day chips, compact actions and open-slot empty states.
- Payments: one existing navigation entry, icon tabs, distinct confirmed/pending
  cards and exact Indian rupee formatting, including Indian digit grouping without
  floating-point conversion. Existing receipt confirmation and settings security
  retained. Gross collections, refunds, service exclusions, seller attestation and
  lack of bank verification remain disclosed. No payouts/withdrawals/UPI activation.
- Reviews: truthful average/count, fractional star display, existing type filters,
  review cards and empty states. No fabricated ratings or reviews.

Changed source files:

- `src/components/SellerUI.tsx` — additive filter, star and empty-state primitives;
  compatible status labels for operational pages.
- `src/components/SellerOrderStats.tsx`
- `src/components/SellerOrderList.tsx` (new)
- `src/pages/OrderPages.tsx` — seller-only list branch; buyer view retained.
- `src/pages/SellerServices.tsx` — Bookings branch only; service catalogue retained.
- `src/pages/SellerAvailability.tsx`
- `src/components/SellerPaymentOverview.tsx`
- `src/components/SellerPaymentTabs.tsx`
- `src/pages/SellerPayments.tsx`
- `src/pages/PaymentSettingsPages.tsx` — seller content only.
- `src/pages/SellerReviews.tsx`
- `src/utils/sellerMoney.ts` (new)
- `src/styles/seller-workspace.css` — seller-scoped operational-page styles.

Tests: `src/pages/SellerOperationsRefinement.test.tsx` (new),
`src/pages/SellerPayments.test.tsx`, `src/pages/PaymentsPage.test.tsx`.
Capture harness: `scripts/seller_phase2_screenshots.mjs`.

Validation:

- **40 tests passed across five directly affected files**: the three files above,
  PaymentSettingsPages and SellerModule. Covers filters, exact rupee formatting,
  statistics endpoint selection, real review values, weekly saves, booking form
  placement and existing payment interactions.
- **One TypeScript validation passed:** `node node_modules/typescript/bin/tsc -b`.
- **One browser pass**, 14 captures: seven views at 1440 px and 390 px. No runtime
  errors, page alerts, broken images or horizontal overflow; one Notifications
  destination per captured shell. Existing synthetic account reused. No workflow
  writes or demo record creation; sign-in only created normal authentication state.
- No production build or full regression suite run. Git diff whitespace check passed.

Screenshots: `docs/security/evidence/seller-phase2-2026-11-28/`

| View | Desktop | Mobile |
|---|---|---|
| Orders | `orders-1440.png` | `orders-390.png` |
| Bookings | `bookings-1440.png` | `bookings-390.png` |
| Availability | `availability-1440.png` | `availability-390.png` |
| Payments Overview | `payments-overview-1440.png` | `payments-overview-390.png` |
| Payment History | `payments-history-1440.png` | `payments-history-390.png` |
| Payment Settings | `payments-settings-1440.png` | `payments-settings-390.png` |
| Reviews | `reviews-1440.png` | `reviews-390.png` |

Structured browser results: `results.json` in that directory.

Limits: browser screenshots use truthful new-account empty order/booking/review
states; populated cases are covered by frontend fixtures, not live transactions.
Physical devices were not inspected. Existing functional blockers remain unchanged.
Order status filters apply only to the loaded page and do not imply global filtering.

No backend changes, migrations, dependencies, buyer/admin redesign, deployment,
commit or push. Existing untracked files preserved; temporary editing helpers
created in this phase were removed. HEAD remains `3a79b6f` on
`feature/seller-dashboard-20261128`. Database revision remains 0019.

Inspection: http://127.0.0.1:5173/seller/orders
