import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

test.setTimeout(60000)

const employee = {
  id: 2, employee_code: 'EMP002', first_name: 'Asha', last_name: 'Nair', full_name: 'Asha Nair',
  unit_id: 10, unit_name: 'Pune', department_id: 20, department_name: 'Operations',
  employment_type: 'FULL_TIME', status: 'ACTIVE', created_at: '2026-12-01T00:00:00'
}
const hr = {
  id: 1, employee_id: 1, email: 'hr@example.invalid', username: 'hr-user', is_active: true,
  is_superuser: false, is_verified: true, must_change_password: false,
  role: 'HR_ADMIN', business_role: 'HR_ADMIN', scope_type: 'UNIT', permissions: ['employee.view', 'user.update']
}
const emptyPage = { items: [], total: 0, page: 1, page_size: 25, total_pages: 1 }
const resetUrl = '**/api/hrms/auth/hr/employees/2/password-reset'

async function signIn(page: Page, overrides = {}) {
  const user = { ...hr, ...overrides }
  const workspace = user.permissions.includes('user.update') ? 'HR' : 'TEAM'
  await page.route('**/api/session/me', route => route.fulfill({ status: 401, json: {} }))
  await page.route('**/api/session/login', route => route.fulfill({ json: { ...hr, ...overrides } }))
  await page.route('**/api/hrms/**', (route) => {
    const path = new URL(route.request().url()).pathname
    let json: unknown = emptyPage
    if (path === '/api/hrms/employees/') {
      json = { ...emptyPage, items: [employee, { ...employee, id: 1, full_name: 'HR User', employee_code: 'HR001' }], total: 2 }
    } else if (path === '/api/hrms/employees/2') {
      json = employee
    } else if (path === '/api/hrms/org/organization') {
      json = { name: 'People', logo_url: null }
    } else if (path.endsWith('my-pending-counts')) {
      json = { total: 0 }
    }
    return route.fulfill({ json })
  })
  await page.goto(`/login?redirect=${encodeURIComponent(`/employees?workspace=${workspace}`)}`)
  await expect(page.locator('.auth-theme-toggle')).toBeVisible()
  await page.waitForFunction(() => (document.querySelector('#__nuxt') as Element & { __vue_app__?: { config: { globalProperties: { $nuxt?: { isHydrating: boolean } } } } })?.__vue_app__?.config.globalProperties.$nuxt?.isHydrating === false)
  await page.getByLabel('Mobile number or username').fill('hr-user')
  await page.getByLabel('Password', { exact: true }).fill('Example-password-123')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/employees\?workspace=(HR|TEAM)$/, { timeout: 30000 })
  await expect(page.getByRole('heading', { name: 'Employees', exact: true })).toBeVisible({ timeout: 15000 })
  await expect(page.getByRole('row').filter({ hasText: 'EMP002' })).toBeVisible()
}

async function openReset(page: Page) {
  await page.getByRole('row').filter({ hasText: 'EMP002' }).getByRole('button', { name: 'More options' }).click()
  await page.getByRole('menuitem', { name: 'Reset password' }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
}

async function enterPassword(page: Page) {
  await page.getByLabel('Temporary password', { exact: true }).fill('Temporary-example-9284!')
  await page.getByLabel('Confirm temporary password').fill('Temporary-example-9284!')
}

test('HR resets the selected employee from the directory and clears the modal', async ({ page }) => {
  await signIn(page)
  let requests = 0
  await page.route(resetUrl, async (route) => {
    requests++
    expect(route.request().method()).toBe('POST')
    expect(route.request().postDataJSON()).toEqual({ temporary_password: 'Temporary-example-9284!' })
    await route.fulfill({ json: { message: 'Temporary password set.', sessions_revoked: true } })
  })
  await openReset(page)
  const dialog = page.getByRole('dialog')
  await expect(dialog).toContainText('Asha Nair')
  await expect(dialog).toContainText('EMP002')
  await expect(dialog).toContainText('Pune · Operations')
  await expect(page.getByLabel('Temporary password', { exact: true })).toBeFocused()
  await expect(page.getByLabel('Temporary password', { exact: true })).not.toHaveAttribute('aria-invalid', 'true')
  await page.screenshot({ path: 'test-results/auth/hr-reset-desktop.png', animations: 'disabled' })
  await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
  await expect(dialog).toContainText('Enter a temporary password.')
  expect(requests).toBe(0)
  await enterPassword(page)
  await page.getByLabel('Confirm temporary password').fill('mismatch')
  await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
  await expect(dialog).toContainText('The passwords do not match.')
  expect(requests).toBe(0)
  await dialog.getByRole('button', { name: 'Show password', exact: true }).first().click()
  await expect(page.getByLabel('Temporary password', { exact: true })).toHaveAttribute('type', 'text')
  await enterPassword(page)
  await page.getByLabel('Confirm temporary password').press('Enter')
  await expect(dialog).not.toBeVisible()
  await expect(page.getByText('Temporary password set', { exact: true })).toBeVisible()
  expect(requests).toBe(1)
  await openReset(page)
  await expect(page.getByLabel('Temporary password', { exact: true })).toHaveValue('')
  await expect(page.getByLabel('Temporary password', { exact: true })).toHaveAttribute('type', 'password')
  await enterPassword(page)
  await page.getByRole('button', { name: 'Cancel', exact: true }).click()
  await openReset(page)
  await expect(page.getByLabel('Confirm temporary password')).toHaveValue('')
})

test('profile reset works on mobile and keeps the target visible', async ({ page }) => {
  await signIn(page)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('link', { name: /Asha Nair/ }).filter({ visible: true }).click()
  await page.getByRole('button', { name: 'Reset password', exact: true }).click()
  await expect(page.getByRole('dialog')).toContainText('EMP002')
  await enterPassword(page)
  await expect(page.getByRole('button', { name: 'Set temporary password', exact: true })).toBeInViewport()
  await expect(page.getByRole('button', { name: 'Cancel', exact: true })).toBeInViewport()
  await page.screenshot({ path: 'test-results/auth/hr-reset-mobile.png', animations: 'disabled' })
})

for (const [status, detail, expected] of [
  [400, 'Use at least 8 characters.', 'Use at least 8 characters.'],
  [403, 'Forbidden', 'You no longer have permission'],
  [404, 'Employee has no login account', 'login account could not be found'],
  [503, 'Unavailable', 'Could not confirm the password reset']
] as const) {
  test(`reset handles ${status} without reporting success`, async ({ page }) => {
    await signIn(page)
    await page.route(resetUrl, route => route.fulfill({ status, json: { detail } }))
    await openReset(page)
    await enterPassword(page)
    await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
    await expect(page.getByRole('dialog')).toContainText(expected)
    await expect(page.getByText('Temporary password set', { exact: true })).not.toBeVisible()
  })
}

test('pending reset cannot be dismissed or submitted twice', async ({ page }) => {
  await signIn(page)
  let release!: () => void
  const pending = new Promise<void>((resolve) => {
    release = resolve
  })
  let requests = 0
  await page.route(resetUrl, async (route) => {
    requests++
    await pending
    await route.fulfill({ json: { message: 'Set', sessions_revoked: true } })
  })
  await openReset(page)
  await enterPassword(page)
  await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Set temporary password', exact: true })).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Cancel', exact: true })).toBeDisabled()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByLabel('Temporary password', { exact: true })).toBeDisabled()
  expect(requests).toBe(1)
  release()
  await expect(page.getByRole('dialog')).not.toBeVisible()
})

test('employees without permission and HR own account have no reset action', async ({ page }) => {
  await signIn(page, { permissions: ['employee.view', 'leave.approve'], business_role: 'DEPARTMENT_MANAGER', role: 'DEPARTMENT_MANAGER' })
  await page.getByRole('row').filter({ hasText: 'EMP002' }).getByRole('button', { name: 'More options' }).click()
  await expect(page.getByRole('menuitem', { name: 'Reset password' })).not.toBeVisible()
  await page.keyboard.press('Escape')
  await page.getByRole('link', { name: /Asha Nair/ }).filter({ visible: true }).click()
  await expect(page.getByRole('button', { name: 'Reset password' })).not.toBeVisible()
})

test('HR cannot reset their own password from employee actions', async ({ page }) => {
  await signIn(page)
  await page.getByRole('row').filter({ hasText: 'HR001' }).getByRole('button', { name: 'More options' }).click()
  await expect(page.getByRole('menuitem', { name: 'Reset password' })).not.toBeVisible()
})

test('expired session redirects to sign in', async ({ page }) => {
  await signIn(page)
  await page.route(resetUrl, route => route.fulfill({ status: 401, json: { detail: 'Expired session' } }))
  await openReset(page)
  await enterPassword(page)
  await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
  await expect(page).toHaveURL(/\/login\?redirect=/)
  await expect(page.getByLabel('Password', { exact: true })).toHaveValue('')
})

test('a connection failure leaves the reset outcome unconfirmed', async ({ page }) => {
  await signIn(page)
  await page.route(resetUrl, route => route.abort('connectionfailed'))
  await openReset(page)
  await enterPassword(page)
  await page.getByRole('button', { name: 'Set temporary password', exact: true }).click()
  await expect(page.getByRole('dialog')).toContainText('Could not confirm the password reset')
  await expect(page.getByText('Temporary password set', { exact: true })).not.toBeVisible()
})
