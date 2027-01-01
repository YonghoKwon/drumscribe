import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'
import pkg from '../../../package.json' with { type: 'json' }

const PAGES = [['practice', '연습'], ['scores', '악보'], ['records', '기록']] as const

for (const [id, name] of PAGES)
  test(`${name}: 넘치지 않고, 접근성 위반이 없고, 밖으로 요청하지 않는다`, async ({ page, baseURL }) => {
    const outside: string[] = []
    const errors: string[] = []
    page.on('request', (r) => { if (!r.url().startsWith(new URL(baseURL!).origin) && !r.url().startsWith('data:')) outside.push(r.url()) })
    page.on('pageerror', (e) => errors.push(e.message))
    await page.goto(`#/${id}`)
    await expect(page.getByRole('heading', { level: 1 })).toHaveText(name)
    await expect(page.getByRole('link', { name: `v${pkg.version}` })).toBeVisible()
    await expect(page.getByRole('navigation').getByRole('link', { name })).toHaveAttribute('aria-current', 'page')
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
    for (const box of await page.locator('a, button, input').evaluateAll((all) => all.map((e) => ({ name: e.textContent, h: e.getBoundingClientRect().height, w: e.getBoundingClientRect().width })))) expect(Math.min(box.h, box.w), `${box.name}`).toBeGreaterThanOrEqual(44)
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([])
    expect(outside).toEqual([])
    expect(errors).toEqual([])
  })

test('드럼 그림 크기를 바꾸면 그림이 바뀌고 다시 열어도 남는다', async ({ page }) => {
  await page.goto('#/practice')
  const kit = page.getByRole('img', { name: '드럼 세트' })
  await page.getByText('드럼 그림 설정', { exact: true }).click()
  const width = async () => (await kit.boundingBox())!.width
  await expect(page.locator('.kit-names')).toBeVisible()
  const size = page.getByRole('slider', { name: '드럼 그림 크기' })
  await size.fill('60')
  const usual = await width()
  await page.getByRole('button', { name: '드럼 그림 크게' }).click()
  await expect(size).toHaveValue('70')
  await expect.poll(width).toBeGreaterThan(usual)
  await size.fill('40')
  await expect.poll(width).toBeLessThan(usual)
  await expect(page.getByRole('button', { name: '드럼 그림 작게' })).toHaveAttribute('aria-disabled', 'true')
  const small = await width()
  await page.reload()
  await page.getByText('드럼 그림 설정', { exact: true }).click()
  await expect(size).toHaveValue('40')
  expect(await width()).toBeCloseTo(small, 0)
  await size.fill('100')
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
})

test('예시 리듬을 켜면 칠 곳이 켜지고, 끄면 모두 꺼진다', async ({ page }) => {
  await page.goto('#/practice')
  await page.getByText('드럼 그림 설정', { exact: true }).click()
  const button = page.getByRole('button', { name: '예시 리듬' })
  await button.click()
  await expect(page.locator('.kit-lit').first()).toBeAttached()
  await expect(page.locator('.kit-now')).toContainText('탐', { timeout: 12_000 })
  await button.click()
  await expect(page.locator('.kit-lit, .kit-next')).toHaveCount(0)
})

test('왼손잡이 배치에서 악기와 이름만 위치를 바꾸고 설정이 남는다', async ({ page }) => {
  const start = new Date('2027-01-01T00:00:00Z')
  await page.clock.install({ time: start })
  await page.goto('#/practice')
  const toggle = page.getByRole('button', { name: '왼손잡이 배치' })
  await page.getByText('드럼 그림 설정', { exact: true }).click()
  const hat = page.locator('[data-hat]')
  const name = page.locator('.kit-names').getByText('하이햇', { exact: true })
  const center = async () => {
    const box = (await page.locator('.kit').boundingBox())!
    return box.x + box.width / 2
  }
  expect((await hat.boundingBox())!.x).toBeLessThan(await center())
  await toggle.press('Space')
  await page.reload()
  await page.getByText('드럼 그림 설정', { exact: true }).click()
  await expect(toggle).toHaveAttribute('aria-pressed', 'true')
  expect((await hat.boundingBox())!.x).toBeGreaterThan(await center())
  const label = await name.evaluate((node) => {
    const { x, right } = node.getBoundingClientRect()
    return { x, right }
  })
  const cymbal = (await hat.boundingBox())!
  expect(label.x).toBeGreaterThan(await center())
  expect(label.x).toBeGreaterThan(cymbal.x)
  expect(label.right).toBeLessThan(cymbal.x + cymbal.width)
  await page.clock.pauseAt(new Date(start.getTime() + 60_000))
  await page.getByRole('button', { name: '예시 리듬' }).click()
  await page.clock.runFor(420)
  await expect(page.locator('.kit-now')).toContainText('하이햇')
  await expect(page.locator('.kit-cues p:last-child')).toContainText('하이햇')
  await expect(page.locator('[data-lamp="closed_hat"]:has(.kit-lit) .kit-next')).toBeAttached()
  await toggle.click()
  expect((await hat.boundingBox())!.x).toBeLessThan(await center())
})

test('작은 아이폰에서도 악기 이름이 보인다', async ({ page }) => {
  for (const [width, height] of [[375, 600], [320, 600], [320, 568], [402, 660], [375, 667]] as const) {
    await page.setViewportSize({ width, height })
    await page.goto('#/practice')
    await page.evaluate(() => localStorage.clear())
    await page.reload()
    await page.getByText('드럼 그림 설정', { exact: true }).click()
    await expect(page.locator('.kit-names')).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0)
    const play = page.getByRole('button', { name: '예시 리듬' })
    await play.click()
    await expect(play).toBeInViewport({ ratio: 1 })
    await expect(page.locator('.kit')).toBeInViewport({ ratio: 1 })
    await expect(page.locator('.kit-cues')).toBeInViewport({ ratio: 1 })
    const nav = (await page.getByRole('navigation').boundingBox())!
    const cues = (await page.locator('.kit-cues').boundingBox())!
    expect(cues.y + cues.height).toBeLessThanOrEqual(nav.y)
  }
})

test('가로로 재생해도 드럼과 안내가 모두 보인다', async ({ page }) => {
  for (const [width, height] of [[568, 320], [667, 375], [844, 390]] as const) {
    await page.setViewportSize({ width, height })
    await page.goto('#/practice')
    await page.reload()
    await page.getByText('드럼 그림 설정', { exact: true }).click()
    await page.getByRole('slider', { name: '드럼 그림 크기' }).fill('100')
    const play = page.getByRole('button', { name: '예시 리듬' })
    await play.click()
    await expect(play).toBeInViewport({ ratio: 1 })
    await expect(page.locator('.kit')).toBeInViewport({ ratio: 1 })
    await expect(page.locator('.kit-cues')).toBeInViewport({ ratio: 1 })
    await expect(page.locator('.kit-controls')).toBeInViewport({ ratio: 1 })
    await expect(page.getByRole('button', { name: '드럼 그림 크게' })).toBeInViewport({ ratio: 1 })
  }
})
