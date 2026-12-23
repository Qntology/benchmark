// OSWorld-local OSWL-05 helper: load the premium-discount UI with a missing model and
// report the startup guidance it shows. Run via run_osworld_local_scenario05.py
// (NODE_PATH must point to the playwright install; env PD_BIN / PD_MODEL_DIR /
// PD_DATA_DIR / PD_SERVER_URL must already be set).
import { createRequire } from 'node:module'
import { spawn } from 'node:child_process'
import { mkdirSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

const require = createRequire(import.meta.url)
const { chromium } = require('playwright')

const [OUT, PORT] = process.argv.slice(2)
const devServer = process.env.PD_DEV_SERVER || fileURLToPath(new URL('../../premium-discount/web/desktop/dev-server.mjs', import.meta.url))
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
mkdirSync(OUT, { recursive: true })

const ui = spawn('node', [devServer], {
  env: { ...process.env, PORT: String(PORT) },
  stdio: ['ignore', 'pipe', 'inherit'],
})
ui.stdout.on('data', (d) => process.stdout.write(String(d)))

let result = { ok: false }
try {
  let up = false
  for (let i = 0; i < 100; i++) {
    try { await fetch(`http://127.0.0.1:${PORT}/`); up = true; break } catch { await sleep(200) }
  }
  if (!up) throw new Error('dev-server did not start')

  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1100, height: 1000 } })
  const pageErrors = []
  page.on('pageerror', (e) => pageErrors.push(String(e.message || e)))
  await page.goto(`http://127.0.0.1:${PORT}/`)
  await page.waitForSelector('#setup:not([hidden])', { timeout: 30000 })
  await sleep(500)
  result = {
    ok: true,
    setupVisible: await page.locator('#setup').isVisible(),
    layoutHidden: await page.locator('#layout').isHidden(),
    title: (await page.textContent('#setupTitle'))?.trim() ?? '',
    error: (await page.textContent('#setupError'))?.trim() ?? '',
    hints: await page.locator('#setupHints li').allTextContents(),
    pageErrors,
  }
  await page.screenshot({ path: `${OUT}/oswl05-startup-guidance.png` })
  await browser.close()
} catch (e) {
  result = { ok: false, error: String(e && e.stack || e) }
} finally {
  ui.kill()
}
process.stdout.write('\nOSWL05_JSON ' + JSON.stringify(result) + '\n')
process.exit(result.ok ? 0 : 1)
