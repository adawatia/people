import { expect, test } from '@playwright/test'
import { createServer } from 'node:http'
import { once } from 'node:events'

test('production manifest, installation dismissal, and offline recovery', async ({ page, context, request }) => {
  async function offerInstall() {
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller))
    await page.evaluate(() => {
      const event = new Event('beforeinstallprompt')
      Object.assign(event, {
        prompt: async () => {
          document.documentElement.dataset.installPrompted = 'true'
        },
        userChoice: Promise.resolve({ outcome: 'accepted' })
      })
      window.dispatchEvent(event)
    })
  }
  await page.goto('/login')
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute('href', '/manifest.webmanifest')
  const worker = await request.get('/sw.js')
  expect(worker.headers()['cache-control']).toContain('no-cache')
  const response = await request.get('/manifest.webmanifest')
  expect(response.ok()).toBe(true)
  const manifest = await response.json()
  expect(manifest).toMatchObject({ id: '/', display: 'standalone', start_url: '/', orientation: 'portrait-primary' })
  for (const icon of manifest.icons) expect((await request.get(icon.src)).ok()).toBe(true)

  const banner = page.getByRole('region', { name: 'Install HR365°' })
  async function expectBannerBelowForm() {
    await expect(banner).toBeVisible()
    await expect(banner).toHaveCSS('position', 'static')
    const form = (await page.locator('.auth-form').boundingBox())!
    expect((await banner.boundingBox())!.y).toBeGreaterThan(form.y + form.height)
  }

  await expectBannerBelowForm()
  await page.getByRole('link', { name: 'Technical administrator sign-in' }).click()
  await expect(page).toHaveURL(/\/admin\/login$/)
  await expectBannerBelowForm()
  await page.getByRole('link', { name: 'Employee sign-in' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await offerInstall()
  await banner.getByRole('button', { name: 'Not now' }).click()
  await page.reload()
  await expect(banner).toHaveCount(0)
  await page.evaluate(() => localStorage.removeItem('hr365_pwa_install_dismissed_at'))
  await page.reload()
  await expect(banner).toBeVisible()
  await offerInstall()
  await banner.getByRole('button', { name: 'Install app' }).click()
  await expect(page.locator('html')).toHaveAttribute('data-install-prompted', 'true')
  await expect(banner).toHaveCount(0)

  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller))
  await page.reload()
  await expect(page.getByRole('heading', { name: 'You’re offline' })).toHaveCount(0)
  await context.setOffline(true)
  await page.reload()
  await expect(page.getByRole('heading', { name: 'You’re offline' })).toBeVisible()
  await context.setOffline(false)
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible()
})

test('a waiting worker reloads the app after taking control', async ({ page, baseURL }) => {
  // Serve two revisions of the real generated worker on the same origin.
  let revision = 1
  const proxy = createServer(async (incoming, outgoing) => {
    try {
      const source = await fetch(new URL(incoming.url!, baseURL), { redirect: 'manual' })
      const headers = Object.fromEntries(source.headers)
      delete headers['content-length']
      delete headers['content-encoding']
      outgoing.writeHead(source.status, headers)
      const body = Buffer.from(await source.arrayBuffer())
      outgoing.end(incoming.url === '/sw.js'
        ? Buffer.concat([body, Buffer.from(`\n// Test revision ${revision}\n`)])
        : body)
    } catch {
      outgoing.writeHead(502).end()
    }
  })
  proxy.listen(0, '127.0.0.1')
  await once(proxy, 'listening')
  try {
    const address = proxy.address()
    if (!address || typeof address === 'string') throw new Error('Missing test server port')
    await page.goto(`http://127.0.0.1:${address.port}/login`)
    await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller))
    revision = 2
    await page.evaluate(async () => {
      const registration = await navigator.serviceWorker.ready
      await registration.update()
    })
    const banner = page.getByRole('region', { name: 'Update available' })
    await expect(banner).toBeVisible()
    await expect(banner).toHaveCSS('position', 'static')
    const navigation = page.waitForEvent('framenavigated', frame => frame === page.mainFrame())
    await banner.getByRole('button', { name: 'Reload', exact: true }).click()
    await navigation
    await expect(page.getByRole('button', { name: 'Sign in', exact: true })).toBeVisible()
    await expect(banner).toHaveCount(0)
  } finally {
    await page.close()
    proxy.closeAllConnections()
    proxy.close()
  }
})
