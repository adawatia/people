---
version: 1
slug: "app-web-app-pages-index-vue"
primary_target: "app/web/app/pages/index.vue"
related_targets: ["app/web/app/assets/css/dashboard.css", "app/web/app/assets/css/pages.css", "app/web/app/assets/css/mobile-workspace.css", "app/web/app/components/RecordCard.vue", "app/web/app/components/list/ListControls.vue", "app/web/app/components/list/ListPagination.vue", "app/web/app/components/approvals/LeaveCard.vue", "app/web/app/components/dashboard/OwnerDashboard.vue"]
---

## Scope and mode
Operate. Apply the approved mobile-first workforce layout and shared compact card system across workforce pages, retaining existing desktop tables and the Emploi forest green brand. Authentication retains its established composition. Preserve domain props/events, routes, calculations, validation, permissions, and ERP ownership boundaries.

## Direction contract
THESIS: Make frequent workforce tasks comfortable on phones through readable records, visible search, and accessible actions.
OWN-WORLD: Existing forest green and semantic light/dark tokens, system sans, Lucide icons, flat 12px bordered cards, and 16px phone gutters.
STORY: Identify the workspace and page, scan essential facts and status, narrow or reset live filters, act within permissions, and recover from failures while retaining successful results.
FIRST VIEWPORT: Concise heading, existing summary metrics, labelled search/filter toolbar, and compact workforce records. Below 768px, headings are 24px, metrics 26px, record body text 14px, fact labels 12px, and shared record headings 15px. Records wrap long content. Below 1024px advanced filters and sorting move to a bottom drawer while search stays visible; Close dismisses live filters. Below 640px workforce forms fill the viewport with a scrolling body and reachable footer actions.
FORM: Code-led established-world adaptation. Shared RecordCard provides identity, body, and actions slots; domain card components retain props and events. Record sections have 16px padding, increasing to 20px from 640px; facts progress from two to three columns. Phone action buttons are at least 44px high and wrap. Form and filter inputs use 16px text below 640px. Desktop retains existing shell and tables. Use Nuxt drawers and modals with existing validation, loading, empty, updating, error, and retry behavior. No new identity, raster assets, comp, QUALITYBAR, or world seed is required.
FINISH: Independent reviewer disposition ship; detector findings []. Document the approved mobile and card system in token-bearing DESIGN.md and the extension sidecar.

## Verification handoff
Independent finish review returned ship with no material fixes; detector findings were empty. The all-page viewport matrix passed at 360, 390, 430, 768, 1024, 1366, and 1920px in light and dark themes, and focused filter, navigation drawer, form, touch-target, and approval-action checks passed. The 54 current frontend/platform scenarios were verified across the full regression run and focused reruns; six navigation/filter unit tests also passed. Lint and Nuxt type checking passed. The production build passed outside the Windows sandbox; generated-server smoke checks returned HTTP 200 for both sign-in entrances and the emitted stylesheet, including the mobile card styles. Evidence is in `.impeccable/review/`: `mobile.png`, `desktop.png`, `mobile-dark.png`, `desktop-dark.png`, `mobile-form.png`, `mobile-filters.png`, `mobile-menu.png`, `mobile-approval-actions.png`, and `mobile-workflows.png`.

## Spacing refinement
At phone widths, record facts retain DOM reading order and category groups that do not fit become labelled selects with counts and active selection preserved. Single-page lists show their result range and a labelled page-size disclosure without disabled page controls. Filter controls embedded in leave and work-arrangement panels use a shared 16px inset so their edges align with panel headings. Profile facts are grouped by contact and employment without repeating name, role, or employee code; the leave estimate stays prominent beside paired balance facts. Routine MFA guidance can expand, while offline notices remain fully visible.

This refinement passed targeted ESLint, Nuxt type checking, and the production build. Six existing node unit tests passed. Focused Playwright coverage passed for mobile navigation, filter state, approvals/category and page-size selection, form reachability, approval-card wrapping, and workflow reflow. The updated filter-sheet screenshot is `.impeccable/review/mobile-filters.png`.
