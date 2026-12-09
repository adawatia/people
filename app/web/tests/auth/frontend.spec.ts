import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

const day = new Date().toISOString().slice(0, 10)
const emp = { id: 901, employee_code: 'PREVIEW-901', first_name: 'Preview', last_name: 'Employee', full_name: 'Preview Employee', official_email: 'preview@example.invalid', employment_type: 'FULL_TIME', status: 'ACTIVE', department_id: 1, department_name: 'Preview department', unit_id: 1, unit_name: 'Preview unit', designation_name: 'Preview designation', date_of_joining: '2025-01-01', created_at: '2025-01-01T00:00:00Z' }
const permissions = ['employee.view', 'attendance.view', 'attendance.view_department', 'attendance.view_self', 'attendance.process', 'attendance.correct', 'leave.apply', 'leave.view_self', 'leave.approve', 'leave.reject', 'leave.manage', 'leave.cancel', 'work_arrangement.apply', 'work_arrangement.approve', 'work_arrangement.reject', 'work_arrangement.cancel', 'work_arrangement.manage', 'overtime.view_self', 'overtime.view_department', 'overtime.approve', 'shift.assign', 'shift.view_self', 'reports.view', 'reports.attendance', 'reports.leave', 'designation.view']
const user = { id: 901, employee_id: 901, username: 'preview', email: 'preview@example.invalid', first_name: 'Preview', last_name: 'Account', is_active: true, is_verified: true, is_superuser: false, must_change_password: false, role: 'HR_ADMIN', business_role: 'HR_ADMIN', scope_type: 'UNIT', permissions }
const metric = { employeeMetrics: { monthlyPresent: 18, monthlyAbsent: 1, monthlyLeave: 2, overtimeHours: 4, todayStatus: 'PRESENT', punchIn: '09:00', punchOut: null, currentShift: { name: 'Preview day shift', shiftDate: day, startsAt: `${day}T09:00:00+05:30`, endsAt: `${day}T18:00:00+05:30` }, upcomingShift: null, leaveBalances: [] }, unitMetrics: { totalHeadcount: 24, presentCount: 21, leaveCount: 2, pendingLeaves: 1, pendingCorrections: 0 }, pendingApprovals: [{ id: 1, employeeName: 'Preview Employee', detail: 'Annual leave · 2 days', type: 'LEAVE', timeAgo: 'Today' }] }
const org = { id: 1, name: 'Preview unit', headcount: 24, present: 21, absent: 1, on_leave: 2, exceptions: 1, attendance_rate: 87.5, approved_overtime_minutes: 240 }
const leave = { id: 1, employee_id: 901, employee_name: 'Preview Employee', employee_code: 'PREVIEW-901', leave_type_id: 1, leave_type_name: 'Annual leave', from_date: day, to_date: day, days_count: 1, half_day: false, reason: 'Synthetic preview request', status: 'PENDING', applied_at: `${day}T09:00:00Z` }
const paged = <T>(items: T[]) => ({ items, total: items.length, page: 1, page_size: 25, total_pages: 1, has_next: false, has_prev: false })
const fixtures: Record<string, unknown> = {
  'dashboard/metrics': metric,
  'dashboard/technical-metrics': { users: 24, employees: 24, units: 2, departments: 4, designations: 6 },
  'reports/attendance-matrix': { ...paged([{ employee_id: 901, employee_code: 'PREVIEW-901', employee_name: 'Preview Employee', department_name: 'Preview department', day_status_map: { 1: 'P', 2: 'A' }, total_present: 18, total_absent: 1, total_leave: 2 }]), year: 2026, month: 10, total_days_in_month: 31 },
  'reports/leave-summary': { ...paged([{ employee_id: 901, employee_code: 'PREVIEW-901', employee_name: 'Preview Employee', leave_type_name: 'Annual leave', leave_type_code: 'AL', allocated: 24, used: 2, pending: 1, available: 21 }]), year: 2026, breakdown: [{ leave_type_name: 'Annual leave', allocated: 24, used: 2, pending: 1 }] },
  'employees': paged([emp]), 'employees/901': emp,
  'org/organization': { id: 1, name: 'Preview Organization', short_name: 'PREVIEW' },
  'employees/901/work-history': paged([{ id: 1, from_date: '2025-01-01', remarks: 'Synthetic preview history' }]),
  'org/units': paged([{ id: 1, name: 'Preview unit', code: 'PREVIEW', is_active: true }]),
  'org/departments': paged([{ id: 1, name: 'Preview department', code: 'PREVIEW', unit_id: 1, is_active: true }]),
  'designations': paged([{ id: 1, name: 'Preview designation', is_active: true }]),
  'attendance': paged([{ id: 1, employee_id: 901, employee_name: 'Preview Employee', attendance_date: day, status: 'PRESENT', worked_minutes: 480, overtime_minutes: 30, late_minutes: 0, early_exit_minutes: 0 }]),
  'attendance/employee/901/calendar': [],
  'attendance/employee/901/summary': { total_present: 18, total_absent: 1, total_leave: 2, total_overtime_minutes: 240, total_working_days: 22, attendance_percentage: 87.5 },
  'leaves/types': paged([{ id: 1, name: 'Annual leave', code: 'AL', is_paid: true, annual_allocation: 24, requires_approval: true, is_active: true }]),
  'leaves/balance/employee/901': [{ employee_id: 901, leave_type_id: 1, leave_type_name: 'Annual leave', allocated: 24, used: 2, pending: 1, available: 21 }],
  'leaves': paged([leave]), 'work-arrangements': paged([{ ...leave, arrangement_type: 'WORK_FROM_HOME' }]),
  'overtime/employee/901/summary': { total_calculated_minutes: 240, total_approved_minutes: 180, pending_count: 1 },
  'overtime': { ...paged([{ id: 1, employee_id: 901, employee_name: 'Preview Employee', attendance_date: day, calculated_minutes: 60, approved_minutes: 30, status: 'PENDING' }]), summary: { total_calculated_minutes: 240, total_approved_minutes: 180, pending_count: 1 } },
  'shifts': paged([{ id: 1, name: 'Preview shift', start_time: '09:00', end_time: '18:00', grace_minutes: 10, break_minutes: 60, is_active: true }]),
  'shifts/assignments': paged([{ id: 1, employee_id: 901, employee_name: 'Preview Employee', shift_name: 'Preview shift', effective_from: day, status: 'ACTIVE' }]),
  'holidays/lists': paged([{ id: 1, name: 'Preview calendar', from_date: '2026-01-01', to_date: '2026-12-31', weekly_off_day: 'SUNDAY', is_default: true, holidays: [{ id: 1, name: 'Preview holiday', holiday_date: day, is_weekly_off: false }] }]),
  'notifications': paged([{ id: 1, notification_id: 1, notification_type: 'attendance', title: 'Preview notification', message: 'Synthetic preview update', created_at: `${day}T09:00:00Z`, is_read: false }]),
  'notifications/unread-count': { unread_count: 1 }, 'auth/mfa/status': { enabled: false, recovery_codes_remaining: 0 }, 'auth/sessions': [],
  'approval-flows': [], 'approval-flows/assignments': []
}
async function setup(page: Page, workspace = 'HR', overrides: Record<string, unknown> = {}) {
  await page.route('**/api/session/me', r => r.fulfill({ status: 401, json: {} }))
  await page.route('**/api/session/login', r => r.fulfill({ json: { ...user, ...overrides } }))
  await page.route('**/api/hrms/**', async (r) => {
    const u = new URL(r.request().url())
    const path = u.pathname.replace('/api/hrms/', '').replace(/\/$/, '')
    let json = fixtures[path] ?? paged([])
    if (path === 'dashboard/owner') json = { from_date: u.searchParams.get('from_date'), to_date: u.searchParams.get('to_date'), attendance_last_synced_at: `${day}T09:00:00Z`, summary: { active_headcount: 24, present: 21, absent: 1, on_leave: 2, attendance_rate: 87.5, late_or_missed_punches: 1, pending_requests: 1, approved_overtime_minutes: 240 }, trend: [{ date: day, present: 21, absent: 1, on_leave: 2, weekly_off_or_holiday: 0 }], units: [org], departments: [{ ...org, name: 'Preview department' }] }
    if (path === 'dashboard/owner/exceptions') json = { ...paged([emp]), page: Number(u.searchParams.get('page') || 1), total: 26, total_pages: 2 }
    await r.fulfill({ json: r.request().method() === 'GET' ? json : { ...leave, ok: true } })
  })
  await page.goto(`${workspace === 'TECHNICAL' ? '/admin/login' : '/login'}?redirect=${encodeURIComponent(`/?workspace=${workspace}`)}`)
  await page.waitForFunction(() => (document.querySelector('#__nuxt') as Element & { __vue_app__?: { config: { globalProperties: { $nuxt?: { isHydrating: boolean } } } } })?.__vue_app__?.config.globalProperties.$nuxt?.isHydrating === false)
  await page.getByLabel(workspace === 'TECHNICAL' ? 'Technical username' : 'Mobile number or username').fill('preview')
  await page.getByLabel('Password', { exact: true }).fill('synthetic-password')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.locator('.dashboard-summary dd').first()).toContainText(/\d/, { timeout: 30000 })
  await page.addStyleTag({ content: '#nuxt-devtools-container{display:none!important}' })
  await expect(page.locator('.nuxt-loading-indicator')).toHaveCSS('opacity', '0')
}
async function visit(page: Page, name: string) {
  await page.locator('.platform-header').getByRole('button', { name: 'Search pages', exact: true }).click()
  await page.getByRole('dialog', { name: 'Search HR365°' }).getByRole('button', { name, exact: true }).click()
  await expect(page.getByRole('dialog', { name: 'Search HR365°' })).toHaveCount(0)
  await expect(page.locator('.nuxt-loading-indicator')).toHaveCSS('opacity', '0')
}
test('shifts loads the selected tab and keeps its filters independent', async ({ page }) => {
  await setup(page)
  const requests: string[] = []
  page.on('request', (request) => {
    const path = new URL(request.url()).pathname
    if (path.startsWith('/api/hrms/shifts')) requests.push(path)
  })
  await visit(page, 'Shifts')
  await expect(page.getByRole('cell', { name: 'Preview shift', exact: true })).toBeVisible()
  expect(requests.some(path => path.includes('/assignments'))).toBe(false)
  requests.length = 0
  await page.getByRole('group', { name: 'Shift management sections' }).getByRole('button', { name: 'Assignments', exact: true }).click()
  await expect(page.getByRole('cell', { name: 'Preview Employee', exact: true })).toBeVisible()
  expect(requests.some(path => path === '/api/hrms/shifts/')).toBe(false)
  requests.length = 0
  await page.getByRole('searchbox', { name: 'Search', exact: true }).fill('Preview')
  await expect.poll(() => requests.length).toBeGreaterThan(0)
  expect(requests.every(path => path.includes('/assignments'))).toBe(true)
})

test('reports displays its page while data is still loading', async ({ page }) => {
  await setup(page)
  let release: (() => void) | undefined
  const waitForRelease = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/hrms/reports/attendance-matrix**', async (route) => {
    await waitForRelease
    await route.fulfill({ json: fixtures['reports/attendance-matrix'] })
  })
  await page.locator('.platform-header').getByRole('button', { name: 'Search pages', exact: true }).click()
  await page.getByRole('dialog').getByRole('button', { name: 'Reports', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Reports', exact: true })).toBeVisible()
  await expect(page.getByRole('status')).toContainText('Loading results')
  release?.()
  await expect(page.getByRole('rowheader', { name: /Preview Employee/ })).toBeVisible()
})

const routes = ['Dashboard', 'Employees', 'Attendance', 'Leave management', 'Work arrangements', 'Overtime', 'Approvals', 'Shifts', 'Holidays', 'Organization', 'Reports', 'Notifications', 'Profile', 'Settings']
const screenSizes = [
  [320, 468], [360, 540], [375, 567], [390, 744], [412, 815], [430, 832],
  [768, 924], [1024, 668], [1280, 620], [1366, 668], [1920, 980]
] as const

for (const [width, height] of screenSizes) {
  test.describe(`app screens ${width}x${height} at 100%`, () => {
    test.use({ isMobile: width < 768, hasTouch: width < 1024, deviceScaleFactor: width < 768 ? 3 : 1 })
    test('pages, tabs and scrolling', async ({ page }, testInfo) => {
      test.setTimeout(180000)
      await page.setViewportSize({ width, height })
      await page.emulateMedia({ reducedMotion: 'reduce' })
      const errors: string[] = []
      page.on('pageerror', error => errors.push(error.message))
      await setup(page, 'HR', { scope_type: 'ORGANIZATION', permissions: [...permissions, 'workflow.manage'] })

      async function inspect(name: string) {
        const content = page.locator('.people-page')
        await expect(content).toBeVisible()
        await page.evaluate(() => document.fonts.ready)
        expect(await page.evaluate(() => ({ width: innerWidth, scale: window.visualViewport?.scale, zoom: getComputedStyle(document.documentElement).zoom })), name).toEqual({ width, scale: 1, zoom: '1' })
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), name).toBe(true)
        expect(errors, name).toEqual([])
        await page.mouse.move(0, 0)
        await page.screenshot({ path: testInfo.outputPath(`${name.replaceAll(' ', '-')}.png`), fullPage: false, scale: 'css', animations: 'disabled' })
        const lastControl = content.locator('button:visible, a:visible, input:visible, select:visible, textarea:visible').last()
        if (await lastControl.count()) {
          await lastControl.evaluate(el => el.scrollIntoView({ block: 'center' }))
          await expect(lastControl).toBeInViewport({ ratio: 0.99 })
          if (width < 1024) {
            const nav = await page.locator('.platform-mobile-nav').boundingBox()
            const control = await lastControl.boundingBox()
            expect(control!.y + control!.height, `${name}: last control above bottom navigation`).toBeLessThanOrEqual(nav!.y + 1)
          }
        }
        await page.evaluate(() => window.scrollTo(0, 0))
      }

      for (const name of [...routes, 'Approval flows', 'Help']) {
        if (name !== 'Dashboard') await visit(page, name)
        await inspect(name)
        if (name === 'Employees') {
          await page.locator('.people-page').getByRole('link', { name: /Preview Employee/ }).first().click()
          await expect(page.locator('.people-page h1')).toContainText('Preview Employee')
          await inspect('Employee details')
        }
      }
    })
  })
}

for (const [width, height] of [[320, 468], [390, 744], [768, 924], [1280, 620], [1920, 980]] as const) {
  test.describe(`app panels ${width}x${height} at 100%`, () => {
    test.use({ isMobile: width < 768, hasTouch: width < 1024, deviceScaleFactor: width < 768 ? 3 : 1 })
    test('alternate tabs and filter drawers', async ({ page }, testInfo) => {
      test.setTimeout(120000)
      await page.setViewportSize({ width, height })
      await page.emulateMedia({ colorScheme: width === 320 || width === 768 ? 'dark' : 'light', reducedMotion: 'reduce' })
      await setup(page, 'HR', { scope_type: 'ORGANIZATION', permissions: [...permissions, 'workflow.manage'] })
      for (const name of ['Reports', 'Shifts', 'Approvals', 'Organization', 'Approval flows']) {
        await visit(page, name)
        const tabs = page.locator('.people-page [data-page-tabs] > button')
        for (let index = 0; index < await tabs.count(); index++) {
          await tabs.nth(index).click()
          expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name} tab ${index}`).toBe(true)
          const filters = page.getByRole('button', { name: 'Filters', exact: true })
          if (await filters.isVisible()) {
            await filters.click()
            const drawer = page.getByRole('dialog')
            await expect(drawer).toBeVisible()
            await expect.poll(async () => {
              const bounds = await drawer.boundingBox()
              return Boolean(bounds && bounds.x >= -1 && bounds.y >= -1
                && bounds.x + bounds.width <= width + 1 && bounds.y + bounds.height <= height + 1)
            }, { message: `${name}: filter drawer settles inside the viewport` }).toBe(true)
            await drawer.getByRole('button', { name: 'Close', exact: true }).last().click()
            await expect(drawer).not.toBeVisible()
          }
          await page.mouse.move(0, 0)
          await page.screenshot({ path: testInfo.outputPath(`${name.replaceAll(' ', '-')}-${index}.png`), fullPage: false, scale: 'css', animations: 'disabled' })
        }
      }
    })
  })
}

for (const theme of ['light', 'dark'] as const) for (const width of [360, 390, 430, 768, 1024, 1366, 1920]) {
  test(`frontend all pages ${width} ${theme}`, async ({ page }) => {
    test.setTimeout(180000)
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' })
    await page.setViewportSize({ width, height: 900 })
    const errors: string[] = []
    page.on('pageerror', e => errors.push(e.message))
    await setup(page)
    for (const name of routes) {
      if (name !== 'Dashboard') await visit(page, name)
      await expect(page.locator('.people-page')).toBeVisible()
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), `${name} ${width}`).toBe(true)
      expect(errors, name).toEqual([])
      if (width === 390 && ['Reports', 'Shifts', 'Approvals', 'Organization', 'Workflows'].includes(name)) {
        await expect(page.locator('.people-page [data-page-tabs]')).toBeVisible()
      }
      if (width === 390 || width === 1366) {
        await page.addStyleTag({ content: '#nuxt-devtools-container{display:none!important}' })
        await page.mouse.move(0, 0)
        await expect(page.getByRole('tooltip')).toHaveCount(0)
        await page.screenshot({ path: `test-results/auth/frontend-${name.replaceAll(' ', '-')}-${width}-${theme}.png`, fullPage: true, animations: 'disabled' })
      }
      if (name === 'Approvals' && (width === 390 || width === 1366)) {
        await page.screenshot({ path: `../../.impeccable/review/${width === 390 ? 'mobile' : 'desktop'}-${theme}.png`, fullPage: true, animations: 'disabled' })
        if (theme === 'light') await page.screenshot({ path: `../../.impeccable/review/${width === 390 ? 'mobile' : 'desktop'}.png`, fullPage: true, animations: 'disabled' })
      }
      if (name === 'Reports' && width === 390) await page.screenshot({ path: `../../.impeccable/review/mobile-reports-${theme}.png`, fullPage: true, animations: 'disabled' })
      if (name === 'Shifts' && width === 390) await page.screenshot({ path: `../../.impeccable/review/mobile-shifts-${theme}.png`, fullPage: true, animations: 'disabled' })
      if (name === 'Profile' && width === 390) await page.screenshot({ path: '../../.impeccable/review/mobile-profile.png', fullPage: true, animations: 'disabled' })
      if (name === 'Profile' && width === 1366) await page.screenshot({ path: '../../.impeccable/review/desktop-profile.png', fullPage: true, animations: 'disabled' })
      if (name === 'Employees') {
        await page.locator('.people-page').getByRole('link', { name: /Preview Employee/ }).first().click()
        await expect(page.locator('.people-page h1')).toContainText('Preview Employee')
        if (width === 390 || width === 1366) await page.screenshot({ path: `test-results/auth/frontend-Employee-details-${width}-${theme}.png`, fullPage: true, animations: 'disabled' })
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      }
    }
  })
}
test('frontend search clear/reset and optional selection', async ({ page }) => {
  await setup(page)
  await visit(page, 'Employees')
  const search = page.getByRole('searchbox', { name: 'Search', exact: true })
  await search.fill('Preview')
  await page.getByRole('button', { name: 'Clear search', exact: true }).click()
  await expect(search).toHaveValue('')
  await expect(search).toBeFocused()
  await page.getByRole('button', { name: 'All units', exact: true }).click()
  await page.getByRole('option', { name: 'Preview unit', exact: true }).click()
  await page.getByRole('button', { name: 'Clear All units' }).click()
  await expect(page).not.toHaveURL(/unit_id=1/)
  await search.fill('Preview')
  await page.getByRole('button', { name: 'Reset filters' }).click()
  await expect(search).toHaveValue('')
  const employeeHeader = page.getByRole('columnheader', { name: 'Employee' })
  await employeeHeader.getByRole('button').click()
  await expect(page).toHaveURL(/sort_by=name/)
  await expect(employeeHeader).toHaveAttribute('aria-sort', 'ascending')
  await employeeHeader.getByRole('button').click()
  await expect(page).toHaveURL(/sort_order=desc/)
  await expect(employeeHeader).toHaveAttribute('aria-sort', 'descending')
  await page.getByRole('columnheader', { name: 'Status' }).getByRole('button').click()
  await expect(page).toHaveURL(/sort_by=status/)
  await expect(page).not.toHaveURL(/sort_order=desc/)
  await page.getByRole('button', { name: 'All designations', exact: true }).click()
  const designationRequest = page.waitForRequest((request) => {
    const url = new URL(request.url())
    return url.pathname === '/api/hrms/employees/' && url.searchParams.get('designation_id') === '1'
  })
  await page.getByRole('option', { name: 'Preview designation' }).click()
  await designationRequest
  await expect(page).toHaveURL(/designation_id=1/)
  await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page).not.toHaveURL(/designation_id/)
  await expect(page).toHaveURL(/sort_by=status/)
  await expect(page.getByText('Sort by', { exact: true })).toHaveCount(0)
})
test('mobile filter drawer preserves selection and hides empty pagination', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 })
  await setup(page)
  await page.route('**/api/hrms/overtime**', r => r.fulfill({ json: { items: [], total: 0, page: 1, page_size: 25, total_pages: 1, has_next: false, has_prev: false } }))
  await visit(page, 'Approvals')
  const search = page.getByRole('searchbox', { name: 'Search', exact: true })
  await expect(search).toBeVisible()
  const box = await search.boundingBox()
  expect(box?.width ?? 0).toBeGreaterThanOrEqual(170)
  const filtersBtn = page.getByRole('button', { name: 'Filters', exact: true })
  await expect(filtersBtn).toBeVisible()
  await filtersBtn.click()
  await expect(page.getByRole('dialog', { name: 'Filter leave approvals' })).toBeVisible()
  const filterDialog = page.getByRole('dialog')
  await expect(filterDialog.getByText('Sort by', { exact: true })).toHaveCount(0)
  await filterDialog.getByRole('button', { name: /^Date range:/ }).click()
  await filterDialog.getByLabel('From date').fill('2025-03-10')
  await filterDialog.getByLabel('To date').fill('2025-03-01')
  await expect(filterDialog.getByRole('button', { name: 'Apply dates' })).toBeDisabled()
  await expect(filterDialog.getByRole('alert')).toContainText('Enter valid dates')
  await filterDialog.getByLabel('To date').fill('2025-03-20')
  const filteredRequest = page.waitForRequest((request) => {
    const url = new URL(request.url())
    return url.pathname === '/api/hrms/leaves/' && url.searchParams.get('from_date') === '2025-03-10'
  })
  await filterDialog.getByRole('button', { name: 'Apply dates' }).click()
  const filterQuery = new URL((await filteredRequest).url()).searchParams
  expect(filterQuery.get('to_date')).toBe('2025-03-20')
  expect(filterQuery.get('page')).toBe('1')
  await filterDialog.getByRole('button', { name: 'Close', exact: true }).last().click()
  await expect(filtersBtn).toBeFocused()
  await expect(page.getByRole('navigation', { name: 'Results pagination' })).toHaveCount(1)
  await expect(page.getByText(/Showing .* results/)).toBeVisible()
  await expect(page.locator('.list-pagination-options')).toHaveCount(0)
  await filtersBtn.click()
  await filterDialog.getByRole('button', { name: /^Date range:/ }).click()
  await expect(filterDialog.getByLabel('From date')).toHaveValue('10/03/2025')
  await filterDialog.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(filterDialog.getByLabel('From date')).toHaveValue('')
  await filterDialog.getByRole('button', { name: 'Close', exact: true }).last().click()
  const category = page.getByRole('group', { name: 'Approval category' })
  await category.getByRole('button', { name: /Overtime/ }).click()
  await expect(page.getByRole('navigation', { name: 'Results pagination' })).toHaveCount(0)
})
test('executive validation, clear/reset and exception pagination', async ({ page }) => {
  await setup(page, 'EXECUTIVE', { business_role: 'ORGANIZATION_OWNER', scope_type: 'ORGANIZATION', permissions: [...permissions, 'dashboard.view_organization'] })
  for (const theme of ['light', 'dark'] as const) for (const [width, height] of screenSizes) {
    await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' })
    await page.setViewportSize({ width, height })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    if (width === 390 || width === 1366) await page.screenshot({ path: `test-results/auth/dashboard-EXECUTIVE-${width}-${theme}.png`, fullPage: true, animations: 'disabled' })
  }
  await page.getByRole('button', { name: /^Date range:/ }).click()
  await page.getByLabel('From date', { exact: true }).fill('01/01/2099')
  await expect(page.getByRole('button', { name: 'Apply dates', exact: true })).toBeDisabled()
  await expect(page).not.toHaveURL(/owner_from_date/)
  await page.getByRole('button', { name: 'Last 7 days', exact: true }).click()
  await page.getByRole('button', { name: 'Apply dates', exact: true }).click()
  await page.getByRole('button', { name: 'Reset filters' }).click()
  await page.getByRole('button', { name: 'All units', exact: true }).click()
  await page.getByRole('option', { name: 'Preview unit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Department performance' })).toBeVisible()
  await page.getByRole('button', { name: 'Clear unit', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'Unit performance' })).toBeVisible()
  for (const name of [/absent on/, /late or missed punches/, /employees on leave/, /pending requests/]) {
    const trigger = page.locator('.dashboard-attention').getByRole('button', { name })
    await trigger.click()
    await expect(page.getByRole('dialog').getByRole('link', { name: /Preview Employee/ })).toBeVisible()
    await page.getByRole('dialog').getByRole('button', { name: 'Next', exact: true }).click()
    await expect(page.getByRole('dialog').getByText(/Page 2 of 2/)).toBeVisible()
    await page.getByRole('button', { name: 'Close exceptions' }).click()
    await expect(trigger).toBeFocused()
  }
})
for (const [workspace, overrides] of [['MY', { role: 'EMPLOYEE', business_role: null, permissions: ['attendance.view_self', 'leave.apply'] }], ['TEAM', { business_role: 'DEPARTMENT_MANAGER', scope_type: 'DEPARTMENT', permissions: permissions.filter(p => !['leave.manage', 'work_arrangement.manage', 'attendance.process', 'attendance.correct', 'designation.view', 'shift.assign'].includes(p)) }], ['HR', { scope_type: 'ORGANIZATION' }], ['TECHNICAL', { is_superuser: true, role: 'SUPER_ADMIN', business_role: null, permissions: [] }]] as const) {
  test(`dashboard role ${workspace}`, async ({ page }) => {
    test.setTimeout(120000)
    await setup(page, workspace, overrides)
    for (const theme of ['light', 'dark'] as const) for (const [width, height] of screenSizes) {
      await page.emulateMedia({ colorScheme: theme, reducedMotion: 'reduce' })
      await page.setViewportSize({ width, height })
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      if (width === 390 || width === 1366) await page.screenshot({ path: `test-results/auth/dashboard-${workspace}-${width}-${theme}.png`, fullPage: true, animations: 'disabled' })
    }
    if (workspace === 'MY') await expect(page.getByRole('heading', { name: 'Your shifts' })).toBeVisible()
    if (workspace === 'TEAM') await expect(page.getByText('Department members', { exact: true })).toBeVisible()
    if (workspace === 'HR') await expect(page.getByText('Organization members', { exact: true })).toBeVisible()
    if (workspace === 'TECHNICAL') await expect(page.getByRole('heading', { name: 'Your shifts' })).toHaveCount(0)
  })
}

test('frontend failed refresh retains records, retry and empty results stay distinct', async ({ page }) => {
  await setup(page)
  await visit(page, 'Employees')
  await page.route('**/api/hrms/employees/?**', r => r.fulfill({ status: 503, json: { detail: 'Synthetic failure' } }))
  await page.getByRole('searchbox', { name: 'Search', exact: true }).fill('failure')
  await expect(page.getByText('Showing results from the last successful update.', { exact: false })).toBeVisible()
  await expect(page.locator('.people-page').getByRole('link', { name: /Preview Employee/ }).first()).toBeVisible()
  await page.unroute('**/api/hrms/employees/?**')
  await page.getByRole('button', { name: 'Refresh people' }).click()
  await expect(page.getByText('Showing results from the last successful update.', { exact: false })).toHaveCount(0)
  await page.route('**/api/hrms/employees/?**', r => r.fulfill({ json: paged([]) }))
  await page.getByRole('searchbox', { name: 'Search', exact: true }).fill('no matching results')
  await expect(page.locator('.people-page').getByRole('link', { name: /Preview Employee/ })).toHaveCount(0)
  await expect(page.getByText('No employees found', { exact: true })).toBeVisible()
})

test('frontend security password visibility and keyboard enlargement', async ({ page }) => {
  await setup(page)
  await visit(page, 'Settings')
  await expect(page.getByRole('button', { name: 'Show password', exact: true }).first()).toBeVisible()
  await page.getByLabel('Current password', { exact: true }).first().fill('synthetic-password')
  await page.getByRole('button', { name: 'Show password', exact: true }).first().click()
  await expect(page.getByLabel('Current password', { exact: true }).first()).toHaveAttribute('type', 'text')
  await page.setViewportSize({ width: 360, height: 900 })
  await page.addStyleTag({ content: 'html{font-size:200%}' })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test('self-service Nuxt UI forms validate, submit once and restore focus', async ({ page }) => {
  await setup(page, 'MY', { role: 'EMPLOYEE', business_role: null, permissions: ['attendance.view_self', 'leave.apply', 'leave.view_self', 'work_arrangement.apply'] })
  for (const [destination, triggerName, title, minimum] of [['Leave', 'Request leave', 'Request leave', 3], ['Work arrangements', 'New request', 'Request work from home', 5]] as const) {
    await visit(page, destination)
    const trigger = page.getByRole('button', { name: triggerName, exact: true }).first()
    await trigger.click()
    const dialog = page.getByRole('dialog', { name: title })
    await expect(dialog).toBeVisible()
    const submit = dialog.getByRole('button', { name: 'Submit request' })
    await expect(submit).toBeDisabled()
    await dialog.getByLabel('Reason', { exact: true }).fill('a')
    await expect(dialog.getByText(`Enter at least ${minimum} characters.`)).toBeVisible()
    await dialog.getByLabel('Reason', { exact: true }).fill('Synthetic request for frontend testing')
    await expect(submit).toBeEnabled()
    await submit.click()
    await expect(page.locator('[role=dialog]')).toHaveCount(0)
    await expect(trigger).toBeFocused()
  }
})

test('approval rejection keeps existing validation and explicit cancellation', async ({ page }) => {
  await setup(page)
  await visit(page, 'Approvals')
  await page.getByRole('button', { name: 'Reject', exact: true }).first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByRole('heading', { name: 'Reject leave request', exact: true })).toBeVisible()
  await dialog.getByLabel('Rejection reason').fill('a')
  await expect(dialog.getByRole('button', { name: 'Confirm rejection', exact: true })).toBeDisabled()
  await dialog.getByLabel('Rejection reason').fill('Synthetic reason')
  await expect(dialog.getByRole('button', { name: 'Confirm rejection', exact: true })).toBeEnabled()
  await dialog.getByRole('button', { name: 'Keep waiting', exact: true }).click()
  await expect(page.locator('[role=dialog]')).toHaveCount(0)
})

test('dependent filters, fixed page size and notification actions', async ({ page }) => {
  await setup(page)
  await visit(page, 'Employees')
  await page.getByRole('button', { name: 'All units', exact: true }).click()
  await page.getByRole('option', { name: 'Preview unit', exact: true }).click()
  await page.getByRole('button', { name: 'All departments', exact: true }).click()
  await page.getByRole('option', { name: 'Preview department', exact: true }).click()
  await page.getByRole('button', { name: 'Clear All units' }).click()
  await expect(page).not.toHaveURL(/department_id=1/)
  await expect(page).not.toHaveURL(/page_size=/)
  await expect(page).not.toHaveURL(/page=2/)
  await visit(page, 'Notifications')
  await page.getByRole('button', { name: 'Mark all read', exact: true }).click()
  await expect(page.getByText('All caught up', { exact: true })).toBeVisible()
})

test('report tabs retain data alternatives and labeled period controls', async ({ page }) => {
  await setup(page)
  await visit(page, 'Reports')
  await expect(page.getByLabel('Month', { exact: true })).toBeVisible()
  await expect(page.getByRole('region', { name: /Attendance comparison table/ })).toBeVisible()
  await page.getByRole('button', { name: 'Leave summary', exact: true }).click()
  await expect(page.getByLabel('Year', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Leave allocation and usage' })).toBeVisible()
  await expect(page.locator('.people-page').getByText('Preview Employee').first()).toBeVisible()
})

test('work history search refetches history without refetching the employee profile', async ({ page }) => {
  await setup(page)
  await visit(page, 'Employees')
  let profileRequests = 0
  let historyRequests = 0
  await page.route('**/api/hrms/employees/901', (r) => {
    profileRequests++
    return r.fulfill({ json: emp })
  })
  await page.route('**/api/hrms/employees/901/work-history**', (r) => {
    historyRequests++
    const search = new URL(r.request().url()).searchParams.get('search')
    return r.fulfill({ json: paged([{ id: 1, from_date: '2025-01-01', remarks: search ? 'Filtered transfer' : 'Initial assignment' }]) })
  })
  await page.getByRole('link', { name: /Preview Employee/ }).filter({ visible: true }).first().click()
  await expect(page.getByText('Initial assignment', { exact: true })).toBeVisible()
  await page.getByPlaceholder('Search work history notes').fill('transfer')
  await expect(page.getByText('Filtered transfer', { exact: true })).toBeVisible()
  expect(historyRequests).toBe(2)
  expect(profileRequests).toBe(1)
})

test('work history failure preserves the profile and can be retried independently', async ({ page }) => {
  await setup(page)
  await visit(page, 'Employees')
  let fail = true
  await page.route('**/api/hrms/employees/901/work-history**', r => fail
    ? r.fulfill({ status: 503, json: { detail: 'History unavailable' } })
    : r.fulfill({ json: paged([{ id: 1, from_date: '2025-01-01', remarks: 'Recovered history' }]) }))
  await page.getByRole('link', { name: /Preview Employee/ }).filter({ visible: true }).first().click()
  await expect(page.getByRole('heading', { name: 'Preview Employee', exact: true })).toBeVisible()
  await expect(page.getByText('Work history could not be loaded', { exact: true })).toBeVisible()
  fail = false
  await page.getByRole('button', { name: 'Retry work history' }).click()
  await expect(page.getByText('Recovered history', { exact: true })).toBeVisible()
  await expect(page.getByText('Work history could not be loaded', { exact: true })).not.toBeVisible()
})

test('employee and overtime copy actions do not report success when clipboard access fails', async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'clipboard', {
      configurable: true,
      value: { writeText: async () => { throw new DOMException('Clipboard denied', 'NotAllowedError') } }
    })
  })
  await setup(page)
  for (const [destination, action] of [['Employees', 'Copy employee code'], ['Overtime', 'Copy reference #1']]) {
    await visit(page, destination!)
    await page.getByRole('button', { name: 'More options', exact: true }).filter({ visible: true }).first().click()
    await page.getByRole('menuitem', { name: action!, exact: true }).click()
    await expect(page.getByText('Could not copy to clipboard', { exact: true }).last()).toBeVisible()
    await expect(page.getByText(/^Copied /)).not.toBeVisible()
  }
})

test.describe('local calendar defaults', () => {
  test.use({ timezoneId: 'Asia/Kolkata' })

  test('overtime starts in the local month when UTC is still in the previous month', async ({ page }) => {
    await page.clock.setFixedTime(new Date('2026-11-30T20:00:00Z'))
    await setup(page)
    await visit(page, 'Overtime')
    await expect(page.getByLabel('Month', { exact: true })).toHaveValue('12/2026')
  })
})

test('mobile header reserves bottom navigation for tasks and keeps preferences reachable', async ({ page }) => {
  test.setTimeout(90000)
  await page.setViewportSize({ width: 360, height: 800 })
  await setup(page)
  const header = page.locator('.platform-header')
  const bar = page.getByRole('navigation', { name: 'Mobile navigation' })
  await expect(header.getByRole('button', { name: 'Workspace: HR Workspace' })).toBeVisible()
  await expect(bar.getByRole('button', { name: /Workspace/ })).toHaveCount(0)
  await expect(bar.getByRole('link')).toHaveCount(4)
  await expect(bar.getByRole('link', { name: 'Attendance', exact: true })).toBeVisible()
  await expect(header.getByRole('button', { name: 'Switch language' })).not.toBeVisible()
  await page.getByRole('button', { name: 'More', exact: true }).click()
  const drawer = page.getByRole('dialog')
  await expect(drawer.getByRole('link', { name: 'Profile', exact: true })).toBeVisible()
  await expect(drawer.getByRole('link', { name: 'Help', exact: true })).toBeVisible()
  await expect(drawer.getByRole('button', { name: 'Switch language' })).toBeVisible()
  await expect(drawer.getByRole('button', { name: 'Toggle light or dark mode' })).toBeVisible()
  const cards = drawer.locator('.platform-mobile-links a')
  const [firstCard, secondCard] = await Promise.all([cards.nth(0).boundingBox(), cards.nth(1).boundingBox()])
  expect(firstCard && secondCard && secondCard.x > firstCard.x && Math.abs(secondCard.y - firstCard.y) < 2).toBe(true)
  await expect(drawer).toHaveCSS('transform', 'none')
  const footerBefore = await drawer.locator('.platform-mobile-preferences').boundingBox()
  await drawer.locator('[data-slot=body]').evaluate((element) => {
    element.scrollTop = element.scrollHeight
  })
  const footerAfter = await drawer.locator('.platform-mobile-preferences').boundingBox()
  expect(footerBefore && footerAfter && Math.abs(footerAfter.y - footerBefore.y) < 2).toBe(true)
  await drawer.locator('[data-slot=body]').evaluate((element) => {
    element.scrollTop = 0
  })
  await expect(drawer.getByRole('link', { name: 'Attendance', exact: true })).toHaveCount(0)
  await page.screenshot({ path: '../../.impeccable/review/mobile-menu.png', fullPage: false, animations: 'disabled' })
})

test('mobile filters preserve selected values across closing and reset without duplicate controls', async ({ page }) => {
  test.setTimeout(90000)
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page)
  await visit(page, 'Employees')
  const trigger = page.getByRole('button', { name: 'Filters', exact: true })
  await trigger.click()
  const drawer = page.getByRole('dialog')
  await drawer.getByRole('button', { name: 'All units', exact: true }).click()
  await page.getByRole('option', { name: 'Preview unit', exact: true }).click()
  await expect(page).toHaveURL(/unit_id=1/)
  await page.screenshot({ path: '../../.impeccable/review/mobile-filters.png', fullPage: false, animations: 'disabled' })
  await drawer.getByRole('button', { name: 'Close', exact: true }).last().click()
  await expect(trigger).toBeFocused()
  await trigger.click()
  await expect(drawer.getByRole('button', { name: 'All units', exact: true })).toContainText('Preview unit')
  await expect(page.getByRole('button', { name: 'All units', exact: true })).toHaveCount(1)
  await drawer.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page).not.toHaveURL(/unit_id=/)
  await drawer.getByRole('button', { name: 'Close', exact: true }).last().click()
  await expect(trigger).toBeFocused()
})

test('mobile leave form fills the viewport and keeps actions reachable in short viewports', async ({ page }) => {
  test.setTimeout(90000)
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page, 'MY', { permissions: ['attendance.view_self', 'leave.apply', 'leave.view_self', 'leave.cancel'] })
  await visit(page, 'Leave')
  await page.getByRole('button', { name: 'Request leave', exact: true }).click()
  const dialog = page.getByRole('dialog', { name: 'Request leave', exact: true })
  await expect(dialog).toBeVisible()
  await expect.poll(async () => {
    const bounds = await dialog.boundingBox()
    return bounds && [Math.round(bounds.x), Math.round(bounds.y), Math.round(bounds.width), Math.round(bounds.height)]
  }).toEqual([0, 0, 390, 844])
  expect((await dialog.getByLabel('Start date', { exact: true }).boundingBox())?.width).toBeGreaterThan(340)
  expect((await dialog.getByRole('checkbox').boundingBox())?.height).toBeLessThan(25)
  await expect(dialog.getByRole('button', { name: 'Submit request' })).toBeDisabled()
  await dialog.getByLabel('Reason', { exact: true }).fill('A planned day away')
  await expect(dialog.getByLabel('Reason', { exact: true })).toHaveCSS('font-size', '16px')
  await page.screenshot({ path: '../../.impeccable/review/mobile-form.png', fullPage: false, animations: 'disabled' })
  await page.setViewportSize({ width: 390, height: 480 })
  const submit = dialog.getByRole('button', { name: 'Submit request' })
  await submit.scrollIntoViewIfNeeded()
  const box = await submit.boundingBox()
  expect(box && box.y >= 0 && box.y + box.height <= 480).toBe(true)
  await dialog.getByRole('button', { name: 'Cancel', exact: true }).click()
  await expect(dialog).not.toBeVisible()
})

test('mobile approval cards wrap long content and disable both actions while saving', async ({ page }) => {
  test.setTimeout(90000)
  await page.setViewportSize({ width: 360, height: 800 })
  await setup(page)
  await page.route('**/api/hrms/leaves/?**', async (route) => {
    await route.fulfill({ json: paged([{ ...leave, employee_name: 'Alexandria Catherine Montgomery Wellington', reason: 'A long request reason that must stay readable on a narrow phone without hiding approval context or actions. '.repeat(3) }]) })
  })
  await visit(page, 'Approvals')
  const card = page.locator('.record-card').first()
  await expect(card).toContainText('Alexandria Catherine')
  expect(await card.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
  let release: () => void = () => {}
  const waiting = new Promise<void>((resolve) => {
    release = resolve
  })
  await page.route('**/api/hrms/leaves/1/approve', async (route) => {
    await waiting
    await route.fulfill({ json: { ...leave, status: 'APPROVED' } })
  })
  const approve = card.getByRole('button', { name: 'Approve leave', exact: true })
  await approve.scrollIntoViewIfNeeded()
  const actionBounds = await approve.boundingBox()
  const barBounds = await page.locator('.platform-mobile-nav').boundingBox()
  expect(actionBounds && barBounds && actionBounds.y + actionBounds.height <= barBounds.y).toBe(true)
  await page.mouse.move(0, 0)
  await page.screenshot({ path: '../../.impeccable/review/mobile-approval-actions.png', fullPage: false, animations: 'disabled' })
  await approve.click()
  await expect(card.getByRole('button', { name: 'Reject', exact: true })).toBeDisabled()
  await expect(card.getByRole('button', { name: 'Approve leave', exact: true })).toBeDisabled()
  release()
  await expect(card.getByRole('button', { name: 'Approve leave', exact: true })).toBeEnabled()
})

test('workflow editor and help reflow on narrow phones and tablets', async ({ page }) => {
  test.setTimeout(90000)
  await page.setViewportSize({ width: 360, height: 800 })
  await setup(page, 'HR', { permissions: [...permissions, 'workflow.manage'] })
  await page.route('**/api/hrms/approval-flows/**', route => route.fulfill({ json: [] }))
  await visit(page, 'Approval flows')
  await expect(page.getByRole('heading', { name: 'Approval Flow Creator', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Flow Builder & Simulator', exact: true }).first().click()
  await expect(page.getByRole('heading', { name: 'Create approval flow', exact: true })).toBeVisible()
  for (const width of [360, 430, 768, 1024]) {
    await page.setViewportSize({ width, height: 800 })
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  }
  await page.setViewportSize({ width: 360, height: 800 })
  await page.screenshot({ path: '../../.impeccable/review/mobile-workflows.png', fullPage: true, animations: 'disabled' })
  await visit(page, 'Help')
  await expect(page.getByRole('heading', { name: 'Help & Documentation', exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
})

test.describe('touch navigation', () => {
  test.use({ isMobile: true, hasTouch: true, viewport: { width: 390, height: 844 } })

  test('workspace switching, account controls and theme work by touch', async ({ page }) => {
    test.setTimeout(90000)
    await setup(page)
    const switcher = page.locator('.platform-header').getByRole('button', { name: 'Workspace: HR Workspace' })
    await switcher.tap()
    await page.getByRole('dialog').getByRole('button', { name: 'My Workspace', exact: true }).tap()
    await expect(page).toHaveURL(/workspace=MY/)
    await page.getByRole('button', { name: 'More', exact: true }).tap()
    const drawer = page.getByRole('dialog')
    await expect(drawer.getByRole('link', { name: 'Profile', exact: true })).toBeVisible()
    await drawer.getByRole('button', { name: 'Toggle light or dark mode' }).tap()
    await drawer.getByRole('button', { name: 'Switch language' }).tap()
    await expect(page.getByRole('menuitem', { name: 'English' })).toBeVisible()
    await page.getByRole('menuitem', { name: 'हिन्दी (Hindi)' }).tap()
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  })
})

test('scoped attendance filters the server result and leaves no empty drawer', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page)
  await page.route(url => url.pathname === '/api/hrms/attendance/', async (route) => {
    const url = new URL(route.request().url())
    const absent = url.searchParams.get('status') === 'ABSENT'
    if (absent) {
      expect(url.searchParams.get('page')).toBe('1')
      expect(url.searchParams.has('from_date')).toBe(true)
      expect(url.searchParams.has('to_date')).toBe(true)
    }
    await route.fulfill({ json: paged([{
      id: 1, employee_id: absent ? 902 : 901, attendance_date: day,
      status: absent ? 'ABSENT' : 'PRESENT', worked_minutes: 0, overtime_minutes: 0
    }]) })
  })
  await visit(page, 'Attendance')
  await expect(page.getByText('Employee #901', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Filters', exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Absent', exact: true }).click()
  await expect(page.getByText('Employee #902', { exact: true })).toBeVisible()
  await expect(page.getByText('Employee #901', { exact: true })).toHaveCount(0)
  await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page.getByText('Employee #901', { exact: true })).toBeVisible()
  const month = page.getByLabel('Month', { exact: true })
  await month.fill('03/2025')
  await month.press('Enter')
  await expect(page).toHaveURL(/month=2025-03/)
  await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page).not.toHaveURL(/month=/)
})

test('attendance uses desktop width and exposes period shortcuts', async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 })
  await setup(page)
  await visit(page, 'Attendance')
  const filters = page.locator('.list-controls').first()
  const quick = filters.locator('.list-controls-quick')
  expect((await filters.boundingBox())?.width).toBeGreaterThan(800)
  expect(await quick.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true)
  await expect(quick.getByRole('button', { name: 'Holiday', exact: true })).toBeVisible()

  const periods = page.getByRole('group', { name: 'Choose a period' })
  const [presetsBox, monthBox] = await Promise.all([periods.boundingBox(), page.getByLabel('Month', { exact: true }).boundingBox()])
  expect(presetsBox && monthBox && Math.abs(presetsBox.y + presetsBox.height - monthBox.y - monthBox.height) < 4).toBe(true)
  await expect(periods.getByRole('button', { name: 'This month' })).toHaveAttribute('aria-pressed', 'true')
  await periods.getByRole('button', { name: 'Last 30 days' }).click()
  await expect(page).toHaveURL(/from_date=/)
  const range = new URL(page.url()).searchParams
  expect((Date.parse(range.get('to_date') || '') - Date.parse(range.get('from_date') || '')) / 86_400_000).toBe(29)
  await expect(periods.getByRole('button', { name: 'Last 30 days' })).toHaveAttribute('aria-pressed', 'true')
  await periods.getByRole('button', { name: 'Last month' }).click()
  await expect(page).not.toHaveURL(/from_date=/)
  await expect(periods.getByRole('button', { name: 'Last month' })).toHaveAttribute('aria-pressed', 'true')

  await page.screenshot({ path: 'test-results/auth/attendance-filters-desktop.png', fullPage: false, animations: 'disabled' })
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(periods.getByRole('button', { name: 'Last 30 days' })).toBeVisible()
  expect(await quick.evaluate(element => element.scrollWidth <= element.clientWidth)).toBe(true)
  await expect(quick.getByRole('button', { name: 'Holiday', exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.screenshot({ path: 'test-results/auth/attendance-filters-mobile.png', fullPage: false, animations: 'disabled' })
})

test('organization report scope reaches the API and a new unit clears department', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 900 })
  await setup(page, 'HR', { scope_type: 'ORGANIZATION' })
  await visit(page, 'Reports')
  await page.getByRole('button', { name: 'All departments', exact: true }).click()
  await page.getByRole('option', { name: 'Preview department' }).click()
  await expect(page).toHaveURL(/department_id=1/)
  await page.getByRole('button', { name: 'All units', exact: true }).click()
  const request = page.waitForRequest((item) => {
    const url = new URL(item.url())
    return url.pathname.endsWith('/reports/attendance-matrix') && url.searchParams.get('unit_id') === '1'
  })
  await page.getByRole('option', { name: 'Preview unit' }).click()
  expect(new URL((await request).url()).searchParams.has('department_id')).toBe(false)
  await expect(page).not.toHaveURL(/department_id=/)
})

test('restricted reports show search without scope filters', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page)
  await visit(page, 'Reports')
  await expect(page.getByRole('searchbox', { name: 'Search', exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Filters', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'All units', exact: true })).toHaveCount(0)
})

test('correction status updates history without reloading the attendance calendar', async ({ page }) => {
  await setup(page, 'MY')
  let calendarRequests = 0
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.endsWith('/attendance/employee/901/calendar')) calendarRequests++
  })
  await page.route(url => url.pathname.endsWith('/attendance/corrections'), async (route) => {
    const status = new URL(route.request().url()).searchParams.get('status')
    await route.fulfill({ json: paged(status === 'APPROVED'
      ? [{ id: 2, reason: 'Approved punch update', status: 'APPROVED' }]
      : [{ id: 1, reason: 'Pending punch update', status: 'PENDING' }]) })
  })
  await visit(page, 'Attendance')
  const history = page.getByRole('region', { name: 'Correction history' })
  await expect(history.getByText('Pending punch update')).toBeVisible()
  const previousCalendarRequests = calendarRequests
  await history.getByRole('button', { name: 'Approved', exact: true }).click()
  await expect(history.getByText('Approved punch update')).toBeVisible()
  expect(calendarRequests).toBe(previousCalendarRequests)
  await expect(page).toHaveURL(/correction_status=APPROVED/)
})

test('organization shows a drawer only for categories with filters', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page)
  await page.route(url => url.pathname === '/api/hrms/designations/', async (route) => {
    const inactive = new URL(route.request().url()).searchParams.get('is_active') === 'false'
    await route.fulfill({ json: paged([{ id: 1, name: inactive ? 'Inactive designer' : 'Active designer', is_active: !inactive }]) })
  })
  await visit(page, 'Organization')
  const filter = page.getByRole('button', { name: 'Filters', exact: true })
  await expect(filter).toHaveCount(0)
  await page.getByRole('group', { name: 'Organization category' }).getByRole('button', { name: 'Designations' }).click()
  await filter.click()
  const dialog = page.getByRole('dialog')
  await dialog.getByRole('combobox', { name: 'Designation status' }).click()
  await page.getByRole('option', { name: 'Inactive', exact: true }).click()
  await dialog.getByRole('button', { name: 'Close', exact: true }).last().click()
  await expect(page.getByText('Inactive designer', { exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Reset filters', exact: true }).click()
  await expect(page).toHaveURL(/tab=designations/)
  await expect(page.getByText('Active designer', { exact: true })).toBeVisible()
})

test('long lookup names wrap and single-page options have no pagination', async ({ page }, testInfo) => {
  const name = 'Hyderabad Engineering, Operations and Customer Implementation Centre'
  await setup(page)
  await page.route(url => url.pathname === '/api/hrms/org/units', route => route.fulfill({
    json: paged([{ id: 1, name, is_active: true }])
  }))
  await visit(page, 'Organization')
  await page.getByRole('group', { name: 'Organization category' }).getByRole('button', { name: 'Departments' }).click()

  for (const [width, darkMode] of [[1440, true], [390, false]] as const) {
    await page.setViewportSize({ width, height: 820 })
    await page.emulateMedia({ colorScheme: darkMode ? 'dark' : 'light' })
    if (width < 1024) await page.getByRole('button', { name: 'Filters', exact: true }).click()
    const lookup = page.getByRole('button', { name: 'All units', exact: true })
    await lookup.click()
    const option = page.getByRole('option', { name, exact: true })
    await expect(option).toHaveCSS('white-space', 'normal')
    await expect(page.getByRole('button', { name: /Next.*options/i })).toHaveCount(0)
    expect(await option.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath(`lookup-${width}.png`), animations: 'disabled' })
    await option.click()
    const selected = lookup.getByText(name, { exact: true })
    await expect(selected).toBeVisible()
    await expect(selected).toHaveCSS('white-space', 'normal')
    expect(await selected.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
  }
})

test('overtime applies a typed range, escapes the calendar and restores the month on Back', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await setup(page, 'MY')
  await page.route(url => url.pathname === '/api/hrms/overtime/', async (route) => {
    const query = new URL(route.request().url()).searchParams
    const inRange = query.get('from_date') === '2025-03-10' && query.get('to_date') === '2025-03-20'
    await route.fulfill({ json: paged(inRange
      ? [{ id: 5, employee_id: 901, attendance_date: '2025-03-15', calculated_minutes: 60, status: 'PENDING' }]
      : []) })
  })
  await visit(page, 'Overtime')
  const openRange = page.getByRole('button', { name: 'Custom range', exact: true }).first()
  await openRange.press('Enter')
  const calendar = page.getByRole('button', { name: 'Open calendar', exact: true })
  await calendar.press('Enter')
  await expect(page.locator('.period-calendar')).toBeVisible()
  await page.locator('.period-calendar [tabindex="0"]').first().press('ArrowRight')
  await page.keyboard.press('Escape')
  await expect(page.locator('.period-calendar')).toHaveCount(0)
  await expect(calendar).toBeFocused()
  await page.getByLabel('From date', { exact: true }).fill('10/03/2025')
  await page.getByLabel('To date', { exact: true }).fill('2025-03-20')
  const request = page.waitForRequest((item) => {
    const url = new URL(item.url())
    return url.pathname === '/api/hrms/overtime/' && url.searchParams.get('from_date') === '2025-03-10'
  })
  await page.getByRole('button', { name: 'Apply dates', exact: true }).press('Enter')
  expect(new URL((await request).url()).searchParams.get('to_date')).toBe('2025-03-20')
  await expect(page.getByText('10/03/2025 – 20/03/2025')).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Overtime hours', exact: true })).toHaveCount(0)
  await page.goBack()
  await expect(page.getByLabel('Month', { exact: true })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Overtime hours', exact: true })).toBeVisible()

  await openRange.click()
  await page.getByLabel('From date', { exact: true }).fill('01/03/2025')
  await page.getByLabel('To date', { exact: true }).fill('02/03/2025')
  await calendar.click()
  await page.locator('.period-calendar [data-value="2025-03-10"]').click()
  await page.locator('.period-calendar [data-value="2025-03-20"]').click()
  await expect(page.getByLabel('From date', { exact: true })).toHaveValue('10/03/2025')
  await expect(page.getByLabel('To date', { exact: true })).toHaveValue('20/03/2025')
  const calendarRequest = page.waitForRequest((item) => {
    const url = new URL(item.url())
    return url.pathname === '/api/hrms/overtime/' && url.searchParams.get('from_date') === '2025-03-10'
  })
  await page.getByRole('button', { name: 'Apply dates', exact: true }).click()
  expect(new URL((await calendarRequest).url()).searchParams.get('to_date')).toBe('2025-03-20')
})

test('workflow tabs keep their complete labels on desktop and mobile', async ({ page }, testInfo) => {
  await setup(page, 'HR', { permissions: [...permissions, 'workflow.manage'] })
  await page.route(url => /\/api\/hrms\/approval-flows\/(?:assignments)?$/.test(url.pathname), route => route.fulfill({ json: [] }))
  await visit(page, 'Approval flows')
  for (const width of [1440, 1024, 360]) {
    await page.setViewportSize({ width, height: 820 })
    await page.emulateMedia({ colorScheme: width === 1024 ? 'light' : 'dark' })
    const tabs = page.getByRole('group', { name: 'Approval Flow Creator', exact: true })
    const rules = tabs.getByRole('button', { name: 'Approval Rules', exact: true })
    const builder = tabs.getByRole('button', { name: 'Flow Builder & Simulator', exact: true })
    await expect(rules).toBeVisible()
    await expect(builder).toBeVisible()
    expect(await builder.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
    await page.screenshot({ path: testInfo.outputPath(`workflow-${width}.png`), animations: 'disabled' })
    await builder.click()
    await expect(builder).toHaveAttribute('aria-pressed', 'true')
    await rules.click()
    await expect(rules).toHaveAttribute('aria-pressed', 'true')
  }
})
