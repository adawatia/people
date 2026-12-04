---
version: 1
slug: "app-web-app-layouts-default-vue"
primary_target: "app/web/app/layouts/default.vue"
related_targets: ["app/web/app/assets/css/platform.css", "app/web/app/assets/css/mobile-workspace.css", "app/web/app/components/shell/MobileNav.vue", "app/web/app/components/BrandMark.vue"]
---

## Scope and mode
Operate. Adapt the existing Emploi workforce shell for phones and tablets, retaining the forest green brand and compact desktop frame. Preserve routes, authorization, workspace switching, and backend contracts.

## Direction contract
THESIS: Make frequent workforce tasks comfortable on phones through structural navigation and clear access to permitted tasks.
OWN-WORLD: Existing forest green and semantic light/dark tokens, system sans, Lucide icons, flat bordered surfaces, and 16px phone gutters.
STORY: Identify the company and active workspace, reach a permitted task, scan essential facts and status, filter, act, and recover without changing permission or ERP boundaries.
FIRST VIEWPORT: Below 1024px, a compact company mark and labelled workspace control sit beside search and notifications. The header has a 64px minimum height plus top safe-area padding. Home, up to three permitted tasks, and More form the fixed bottom bar. Page content has 16px side gutters and 96px plus safe-area bottom clearance. Workspace selection and More use accessible Nuxt bottom drawers; More retains preferences and sign-out. Desktop keeps the 248px sidebar, optional 72px collapsed rail, and 56px header.
FORM: Code-led adaptation of the established world. Tablet follows the mobile shell below 1024px. Navigation remains permission-driven; current-route styling uses forest fill and ink, and controls preserve accessible names. No replacement identity, new-world seed, concept comp, or raster asset is required.
FINISH: Independent reviewer disposition ship; detector findings []. Token-bearing DESIGN.md and its extension sidecar record the approved structural system.

## Verification handoff
Independent finish review returned ship with no material fixes; detector findings were empty. The all-page viewport matrix passed at 360, 390, 430, 768, 1024, 1366, and 1920px in light and dark themes, and focused filter, navigation drawer, form, touch-target, and approval-action checks passed. The 54 current frontend/platform scenarios were verified across the full regression run and focused reruns; six navigation/filter unit tests also passed. Lint and Nuxt type checking passed. The production build passed outside the Windows sandbox; generated-server smoke checks returned HTTP 200 for both sign-in entrances and the emitted stylesheet, including the mobile card styles. Evidence is in `.impeccable/review/`: `mobile.png`, `desktop.png`, `mobile-dark.png`, `desktop-dark.png`, `mobile-form.png`, `mobile-filters.png`, `mobile-menu.png`, `mobile-approval-actions.png`, and `mobile-workflows.png`.

## Spacing refinement
The mobile shell reports its rendered navigation height to the layout, which uses that measurement plus a 16px reading gap for bottom clearance and focus scrolling. Header icon controls and the workspace control target 48px. The shared 4px spacing rhythm uses 8px control gaps, 12px compact groups, 16px card padding and phone gutters, and 24px section separation. Desktop shell dimensions and permission-filtered destinations remain unchanged.

This refinement passed targeted ESLint, Nuxt type checking, and the production build. Six existing node unit tests passed. Focused Playwright coverage passed for mobile navigation, filter state, approvals/category and page-size selection, form reachability, approval-card wrapping, and workflow reflow. The updated filter-sheet screenshot is `.impeccable/review/mobile-filters.png`.
