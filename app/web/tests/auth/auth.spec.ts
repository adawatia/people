import { expect, test } from '@playwright/test'
import type { Page } from '@playwright/test'

async function open(page: Page, path = '/login') {
  await page.route('**/api/session/me', route => route.fulfill({ status: 401, json: { message: 'Signed out' } }))
  await page.goto(path)
  await expect(page.locator('.auth-shell')).toBeVisible()
  await expect(page.locator('.auth-theme-toggle')).toBeVisible()
  await page.waitForFunction(() => (document.querySelector('#__nuxt') as Element & { __vue_app__?: { config: { globalProperties: { $nuxt?: { isHydrating: boolean } } } } })?.__vue_app__?.config.globalProperties.$nuxt?.isHydrating === false)
}

async function credentials(page: Page) {
  await page.getByLabel(/Mobile number or username|Technical username/).fill('test-user')
  await page.getByLabel('Password', { exact: true }).fill('sample-password')
}

test('workday illustration supports keyboard pause and reduced motion', async ({ page }) => {
  await page.setViewportSize({ width: 1366, height: 768 })
  await page.emulateMedia({ reducedMotion: 'no-preference' })
  await open(page)
  const illustration = page.getByRole('figure', { includeHidden: true })
  const hand = illustration.locator('.workday-clock-hand')
  await expect(hand).toHaveCSS('animation-play-state', 'running')
  const pause = illustration.getByRole('button', { name: 'Pause illustration' })
  await pause.focus()
  await page.keyboard.press('Enter')
  await expect(hand).toHaveCSS('animation-play-state', 'paused')
  await expect(illustration.getByRole('button', { name: 'Play illustration' })).toHaveAttribute('aria-pressed', 'true')
  await page.keyboard.press('Enter')
  await expect(hand).toHaveCSS('animation-play-state', 'running')
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await expect(hand).toHaveCSS('animation-name', 'none')
  await expect(illustration.getByRole('button')).toHaveCount(0)
  await expect(illustration.locator('svg')).toBeVisible()
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(illustration).toBeHidden()
  await expect(illustration).not.toHaveClass(/auth-art--playing/)
})

for (const colorScheme of ['light', 'dark'] as const) {
  for (const width of [360, 390, 768, 1366, 1920]) {
    test(`responsive ${width} ${colorScheme}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme, reducedMotion: 'reduce' })
      await page.setViewportSize({ width, height: 900 })
      for (const path of ['/login', '/admin/login', '/forgot-password']) {
        const errors: string[] = []
        page.on('pageerror', error => errors.push(error.message))
        page.on('console', (message) => {
          if (/hydration/i.test(message.text())) errors.push(message.text())
        })
        await open(page, path)
        await expect(page.locator('html')).toHaveClass(colorScheme === 'dark' ? /dark/ : /light/)
        await expect(page.getByRole('contentinfo')).toContainText('Datlabs. All rights reserved.')
        expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
        await expect(page.locator('.auth-story')).toBeVisible({ visible: path !== '/admin/login' && width >= 1024 })
        expect(errors).toEqual([])
        if (width === 390 || width === 1366) {
          await page.screenshot({ path: `test-results/auth/${path.replaceAll('/', '-')}-${width}-${colorScheme}.png`, fullPage: true })
        }
      }
    })
  }
}

const mobileResolutions = [
  [320, 568], [360, 640], [360, 800], [375, 667], [375, 812],
  [390, 844], [393, 852], [412, 915], [414, 896], [430, 932]
] as const

for (const [width, screenHeight] of mobileResolutions) {
  test.describe(`mobile login ${width}x${screenHeight} at 100%`, () => {
    test.use({ isMobile: true, hasTouch: true, deviceScaleFactor: 3, screen: { width, height: screenHeight } })

    // Browser bars vary by device; exercise a reduced content area as well.
    for (const chromeHeight of [0, 100]) {
      const height = screenHeight - chromeHeight
      test(`viewport ${width}x${height}`, async ({ page }, testInfo) => {
        await page.setViewportSize({ width, height })
        for (const path of ['/login', '/admin/login']) {
          await open(page, path)
          await page.evaluate(() => document.fonts.ready)
          expect(await page.evaluate(() => ({
            width: innerWidth,
            height: innerHeight,
            scale: window.visualViewport?.scale,
            zoom: getComputedStyle(document.documentElement).zoom
          }))).toEqual({ width, height, scale: 1, zoom: '1' })
          expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(width)
          await expect(page.locator('.auth-story')).toBeHidden()
          expect(await page.locator('.auth-form-content').evaluate(el => el.getBoundingClientRect().top)).toBeGreaterThanOrEqual(0)
          // Full-size phones from 360x640 upward should need no page scrolling.
          if (width >= 360 && chromeHeight === 0) {
            const shell = page.locator('.auth-shell')
            expect(await shell.evaluate(el => ({ height: el.clientHeight, content: el.scrollHeight }))).toEqual({ height, content: height })
            await page.locator('.auth-form-content').hover()
            await page.mouse.wheel(0, 500)
            await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
            expect(await page.evaluate(() => window.scrollY)).toBe(0)
            expect(await shell.evaluate(el => el.scrollTop)).toBe(0)
            // High-density mobile emulation can round an edge by a fraction of a CSS pixel.
            await expect(page.getByRole('contentinfo')).toBeInViewport({ ratio: 0.99 })
          }
          await page.screenshot({
            path: testInfo.outputPath(`${path.replaceAll('/', '-')}-${width}x${height}-100pct.png`),
            fullPage: false,
            scale: 'css'
          })
          for (const input of await page.locator('.auth-form input:not([type=checkbox])').all()) {
            expect(await input.evaluate(el => Number.parseFloat(getComputedStyle(el).fontSize))).toBeGreaterThanOrEqual(16)
            await input.scrollIntoViewIfNeeded()
            await input.tap()
            await expect(input).toBeFocused()
            expect(await page.evaluate(() => window.visualViewport?.scale)).toBe(1)
          }
          const submit = page.getByRole('button', { name: 'Sign in', exact: true })
          await submit.scrollIntoViewIfNeeded()
          await expect(submit).toBeInViewport({ ratio: 0.99 })
          expect(await submit.evaluate(el => el.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44)
          await page.getByRole('contentinfo').scrollIntoViewIfNeeded()
          await expect(page.getByRole('contentinfo')).toBeInViewport({ ratio: 0.99 })
        }
      })
    }
  })
}

const desktopResolutions = [
  [1024, 768], [1280, 720], [1280, 800], [1366, 768], [1440, 900],
  [1536, 864], [1600, 900], [1920, 1080], [2560, 1440]
] as const

for (const [width, screenHeight] of desktopResolutions) {
  test.describe(`desktop login ${width}x${screenHeight} at 100%`, () => {
    test.use({ deviceScaleFactor: 1, screen: { width, height: screenHeight } })

    // Also reserve 100 CSS pixels for browser controls and the desktop taskbar.
    for (const chromeHeight of [0, 100]) {
      const height = screenHeight - chromeHeight
      test(`viewport ${width}x${height}`, async ({ page }, testInfo) => {
        await page.setViewportSize({ width, height })
        for (const path of ['/login', '/admin/login']) {
          await open(page, path)
          await page.evaluate(() => document.fonts.ready)
          expect(await page.evaluate(() => ({
            width: innerWidth,
            height: innerHeight,
            scale: window.visualViewport?.scale,
            dpr: devicePixelRatio,
            zoom: getComputedStyle(document.documentElement).zoom
          }))).toEqual({ width, height, scale: 1, dpr: 1, zoom: '1' })
          const shell = page.locator('.auth-shell')
          expect(await shell.evaluate(el => el.scrollHeight <= el.clientHeight)).toBe(true)
          expect(await shell.evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
          await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeInViewport({ ratio: 1 })
          await expect(page.getByRole('contentinfo')).toBeInViewport({ ratio: 1 })
          await page.locator('.auth-form-content').hover()
          await page.mouse.wheel(0, 500)
          await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
          expect(await shell.evaluate(el => el.scrollTop)).toBe(0)
          expect(await page.evaluate(() => window.scrollY)).toBe(0)
          await page.screenshot({
            path: testInfo.outputPath(`${path.replaceAll('/', '-')}-${width}x${height}-100pct.png`),
            fullPage: false,
            scale: 'css'
          })
        }
      })
    }
  })
}

test('desktop login keeps long forms scrollable in short windows', async ({ page }) => {
  for (const path of ['/login', '/admin/login']) {
    await page.setViewportSize({ width: 1024, height: 420 })
    await open(page, path)
    const shell = page.locator('.auth-shell')
    expect(await shell.evaluate(el => el.scrollHeight > el.clientHeight)).toBe(true)
    await page.getByRole('contentinfo').scrollIntoViewIfNeeded()
    await expect(page.getByRole('contentinfo')).toBeInViewport()
    expect(await shell.evaluate(el => el.scrollTop)).toBeGreaterThan(0)
  }
})

test('both account types: visibility, pending, error and correct payload', async ({ page }) => {
  for (const [path, accountType] of [['/login', 'employee'], ['/admin/login', 'super_admin']]) {
    await open(page, path)
    await credentials(page)
    await page.getByRole('button', { name: 'Show password' }).click()
    await expect(page.getByLabel('Password', { exact: true })).toHaveAttribute('type', 'text')
    await page.getByRole('button', { name: 'Hide password' }).click()
    let requests = 0
    await page.route('**/api/session/login', async (route) => {
      requests++
      expect(route.request().postDataJSON().accountType).toBe(accountType)
      await new Promise(resolve => setTimeout(resolve, 300))
      await route.fulfill({ status: 429, headers: { 'Retry-After': '30' }, json: { statusMessage: 'Try again in 30 seconds.' } })
    })
    await page.getByRole('button', { name: /^Sign in/ }).click()
    await expect(page.getByRole('button', { name: /^Sign in/ })).toBeDisabled()
    await page.getByLabel('Password', { exact: true }).press('Enter')
    await expect(page.getByRole('alert')).toContainText(/Too many failed login attempts/i)
    expect(requests).toBe(1)
    await page.unroute('**/api/session/login')
  }
})

test('empty credentials, notice and switching entry points', async ({ page }) => {
  await open(page, '/login?notice=password-changed')
  await expect(page.getByRole('status')).toContainText('Your password was changed')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByRole('alert')).toContainText('Enter your mobile number or username')
  await page.getByRole('link', { name: /Technical administrator/ }).click()
  await expect(page).toHaveURL(/admin\/login/)
  await page.getByRole('link', { name: 'Employee sign-in', exact: true }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test('MFA supports recovery codes, errors and cancellation', async ({ page }) => {
  await page.route('**/api/session/login', route => route.fulfill({ json: { mfa_required: true, mfa_token: 'mock-token', enrollment_required: false, expires_in: 300 } }))
  await page.route('**/api/session/mfa', async (route) => {
    expect(route.request().postDataJSON().code).toBe('ABCD-EFGH')
    await route.fulfill({ status: 401, json: { statusMessage: 'That code was not accepted.' } })
  })
  await open(page)
  await credentials(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Authenticator or recovery code').fill('ABCD-EFGH')
  await expect(page.getByLabel('Authenticator or recovery code')).not.toHaveAttribute('inputmode', 'numeric')
  await page.getByRole('button', { name: 'Verify and sign in' }).click()
  await expect(page.getByRole('alert')).toContainText('That code was not accepted.')
  await page.getByRole('button', { name: 'Back to sign in' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in to HR365°' })).toBeVisible()
})

test('MFA enrollment requires desktop screen and provides recovery key download on desktop', async ({ page }) => {
  await page.route('**/api/session/login', route => route.fulfill({ json: { mfa_required: true, mfa_token: 'mock-token', enrollment_required: true, expires_in: 300 } }))
  await page.route('**/api/session/mfa/enroll', route => route.fulfill({ json: { secret: 'JBSWY3DPEHPK3PXP', otpauth_uri: 'otpauth://totp/People:test?secret=JBSWY3DPEHPK3PXP&issuer=People', recovery_codes: ['ABCD-EFGH', 'IJKL-MNOP'] } }))

  // 1. Mobile screen: verifies desktop requirement advisory is shown and fits viewport
  await page.setViewportSize({ width: 360, height: 640 })
  await open(page, '/admin/login')
  await credentials(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page.getByText('Desktop required for setup')).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)

  // 2. Desktop screen: verifies QR code, manual entry, recovery codes, download and copy options
  await page.setViewportSize({ width: 1280, height: 800 })
  await expect(page.getByRole('img', { name: /QR code/ })).toBeVisible()
  await page.getByRole('button', { name: /Can’t scan/ }).click()
  await expect(page.getByText('JBSW Y3DP EHPK 3PXP')).toBeVisible()
  await expect(page.getByText('ABCD-EFGH', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Download (.txt)' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Copy all' })).toBeVisible()

  // Verify download triggers
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download (.txt)' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('people-mfa-recovery-codes.txt')
})

test('recovery: keyboard submission, mismatch, completion and expiry', async ({ page }) => {
  await page.route('**/api/session/password-recovery/start', route => route.fulfill({ json: { recovery_token: 'mock-recovery' } }))
  await page.route('**/api/session/password-recovery/verify', route => route.fulfill({ json: { recovery_token: 'mock-reset' } }))
  await page.route('**/api/session/password-recovery/reset', async (route) => {
    expect(route.request().postDataJSON()).toEqual({ reset_token: 'mock-reset', new_password: 'New-example-password' })
    await route.fulfill({ json: { message: 'Complete' } })
  })
  await open(page, '/forgot-password')
  await page.getByLabel('Mobile number or username').fill('test-user')
  await page.getByLabel('Mobile number or username').press('Enter')
  await page.getByLabel('Authenticator code').fill('123456')
  await page.getByLabel('Authenticator code').press('Enter')
  await page.getByLabel('New password', { exact: true }).fill('New-example-password')
  await page.getByLabel('Confirm new password').fill('mismatch')
  await page.getByRole('button', { name: 'Set new password' }).click()
  await expect(page.getByRole('alert')).toContainText('The passwords do not match')
  await page.getByLabel('Confirm new password').fill('New-example-password')
  await page.getByRole('button', { name: 'Set new password' }).click()
  await expect(page.getByRole('status')).toContainText('Password changed')
  await open(page, '/forgot-password')
  await page.unroute('**/api/session/password-recovery/verify')
  await page.route('**/api/session/password-recovery/verify', route => route.fulfill({ status: 401, json: { statusMessage: 'Recovery session expired' } }))
  await page.getByLabel('Mobile number or username').fill('test-user')
  await page.getByRole('button', { name: 'Continue' }).click()
  await page.getByLabel('Authenticator code').fill('123456')
  await page.getByRole('button', { name: 'Verify authenticator' }).click()
  await expect(page.getByLabel('Mobile number or username')).toBeVisible()
  await expect(page.getByRole('alert')).toContainText('Your recovery session expired')
})

test('theme persists and enlarged text reflows', async ({ page }) => {
  for (const path of ['/admin/login', '/login']) {
    await open(page, path)
    const wasDark = await page.locator('html').evaluate(el => el.classList.contains('dark'))
    const nextTheme = wasDark ? 'light' : 'dark'
    await page.locator('.auth-theme-toggle').click()
    await expect(page.locator('html')).toHaveClass(new RegExp(nextTheme))
    await page.reload()
    await page.waitForFunction(() => (document.querySelector('#__nuxt') as Element & { __vue_app__?: { config: { globalProperties: { $nuxt?: { isHydrating: boolean } } } } })?.__vue_app__?.config.globalProperties.$nuxt?.isHydrating === false)
    await expect(page.locator('html')).toHaveClass(new RegExp(nextTheme))
    await expect(page.getByRole('button', { name: wasDark ? 'Switch to dark mode' : 'Switch to light mode' })).toBeEnabled()
  }
  await page.setViewportSize({ width: 360, height: 640 })
  await page.addStyleTag({ content: 'html { font-size: 200%; }' })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
  await page.getByLabel('Mobile number or username').focus()
  expect(await page.getByLabel('Mobile number or username').evaluate(el => getComputedStyle(el).outlineStyle !== 'none' || getComputedStyle(el).boxShadow !== 'none')).toBe(true)
})

const signedInUser = {
  id: 1, email: 'test@example.invalid', username: 'test-user', is_active: true,
  is_superuser: false, is_verified: true, must_change_password: false,
  role: 'EMPLOYEE', business_role: null, scope_type: 'SELF', permissions: ['attendance.view_self']
}

test('successful sign-in and MFA preserve redirect and forced password change', async ({ page }) => {
  await page.route('**/api/hrms/**', route => route.fulfill({ status: 503, json: { message: 'Mock backend unavailable' } }))
  await page.route('**/api/session/login', route => route.fulfill({ json: signedInUser }))
  await open(page, '/login?redirect=/attendance')
  await credentials(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/attendance$/)
  await page.unroute('**/api/session/login')
  await page.route('**/api/session/login', route => route.fulfill({ json: { ...signedInUser, must_change_password: true } }))
  await open(page)
  await credentials(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await expect(page).toHaveURL(/\/settings\?change-password=1$/)
  await page.unroute('**/api/session/login')
  await page.route('**/api/session/login', route => route.fulfill({ json: { mfa_required: true, mfa_token: 'mock-token', enrollment_required: false, expires_in: 300 } }))
  await page.route('**/api/session/mfa', route => route.fulfill({ json: { ...signedInUser, must_change_password: true } }))
  await open(page)
  await credentials(page)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByLabel('Authenticator or recovery code').fill('123456')
  await page.getByRole('button', { name: 'Verify and sign in' }).click()
  await expect(page).toHaveURL(/\/settings\?change-password=1$/)
})

for (const path of ['/login', '/admin/login']) {
  for (const width of [360, 427]) {
    test(`${path} stays in place through first render at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 800 })
      await page.emulateMedia({ colorScheme: 'dark' })
      let releaseScripts!: () => void
      const scriptsReady = new Promise<void>((resolve) => {
        releaseScripts = resolve
      })
      await page.route('**/_nuxt/**', async (route) => {
        if (route.request().resourceType() === 'script') await scriptsReady
        await route.continue()
      })

      const heading = page.getByRole('heading', { level: 1 })
      const field = page.getByLabel(/Mobile number or username|Technical username/)
      let firstPaint
      try {
        await page.goto(path, { waitUntil: 'commit' })
        await expect(heading).toBeVisible()
        await expect(field).toHaveCSS('font-size', '16px')
        firstPaint = await heading.boundingBox()
      } finally {
        releaseScripts()
      }

      await expect(page.locator('button.auth-theme-toggle')).toBeVisible()
      const hydrated = await heading.boundingBox()
      expect(Math.abs(hydrated!.y - firstPaint!.y)).toBeLessThanOrEqual(1)
      expect(Math.abs(hydrated!.x - firstPaint!.x)).toBeLessThanOrEqual(1)

      await page.setViewportSize({ width, height: 320 })
      expect(Math.abs((await heading.boundingBox())!.y - hydrated!.y)).toBeLessThanOrEqual(1)
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)
      const submit = page.getByRole('button', { name: 'Sign in', exact: true })
      await submit.scrollIntoViewIfNeeded()
      await expect(submit).toBeInViewport()
    })
  }
}
