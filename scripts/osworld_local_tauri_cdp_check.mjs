// OSWorld-local OSWL-07 helper: connect to the running Tauri WebView2 via CDP
// (WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=--remote-debugging-port=<port>) and check
// window.__TAURI__ / IPC command round trips / window stage size change.
// Run via run_osworld_local_scenario07.py (NODE_PATH must point to the playwright install).
import { createRequire } from 'node:module'
import { existsSync } from 'node:fs'

const require = createRequire(import.meta.url)
const { chromium } = require('playwright')

const [OUT, CDP, PHASE, DATA, SERVER] = process.argv.slice(2)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const result = { ok: false, phase: PHASE }

async function getTauriPage(browser) {
  const deadline = Date.now() + 120000
  while (Date.now() < deadline) {
    for (const context of browser.contexts()) {
      for (const page of context.pages()) {
        try {
          if (
            await page.evaluate(
              () => typeof window.__TAURI__?.core?.invoke === 'function' && document.title === 'premium.discount',
            )
          )
            return page
        } catch {}
      }
    }
    await sleep(1000)
  }
  return null
}

try {
  const browser = await chromium.connectOverCDP(`http://127.0.0.1:${CDP}`)
  result.urls = browser.contexts().flatMap((c) => c.pages().map((p) => p.url()))
  const page = await getTauriPage(browser)
  if (!page) throw new Error('no Tauri page with window.__TAURI__')
  result.title = await page.title()
  result.tauriApi = await page.evaluate(() => typeof window.__TAURI__?.core?.invoke)

  if (PHASE === 'first') {
    let status = null
    const t0 = Date.now()
    while (Date.now() - t0 < 300000) {
      status = await page.evaluate(() => window.__TAURI__.core.invoke('cmd_app_status'))
      if (status && status.ready) break
      await sleep(2000)
    }
    result.appStatus = status && {
      ready: status.ready,
      error: status.error,
      platform: status.platform,
      version: status.version,
    }
    result.size0 = await page.evaluate(() => ({ w: outerWidth, h: outerHeight, iw: innerWidth, ih: innerHeight }))
    await page.screenshot({ path: `${OUT}/tauri-01-stage0.png` })

    // window IPC: clicking the pill asks Rust to resize the overlay window to stage 1 (360x260).
    await page.click('#pill')
    await sleep(1200)
    result.size1 = await page.evaluate(() => ({ w: outerWidth, h: outerHeight, iw: innerWidth, ih: innerHeight }))
    result.stageAfterPill = await page.evaluate(() => document.getElementById('shell')?.dataset.stage ?? null)
    await page.screenshot({ path: `${OUT}/tauri-02-stage1.png` })

    // session restore part 1: QR login through the Tauri IPC commands
    const loginStart = await page.evaluate(() => window.__TAURI__.core.invoke('cmd_login_start'))
    result.loginAddress = loginStart?.address ?? null
    if (result.loginAddress) {
      await fetch(`http://127.0.0.1:${SERVER}/__control`, { method: 'POST', body: JSON.stringify({ verified: true }) })
      let state = null
      const t1 = Date.now()
      while (Date.now() - t1 < 60000) {
        state = await page.evaluate(() => window.__TAURI__.core.invoke('cmd_login_status'))
        if (state?.state === 'signed_in') break
        await sleep(500)
      }
      result.loginState = state?.state ?? null
      result.sessionFileExists = existsSync(`${DATA}/session.json`)
      result.session = await page.evaluate(() => window.__TAURI__.core.invoke('cmd_session', { args: { verify: false } }))
      await page.screenshot({ path: `${OUT}/tauri-03-signed-in.png` })
    }
    result.ok = result.appStatus?.ready === true && result.size1?.h !== result.size0?.h
  } else if (PHASE === 'restore') {
    const session = await page.evaluate(() => window.__TAURI__.core.invoke('cmd_session', { args: { verify: false } }))
    result.session = session
    result.restored = session?.state === 'signed_in'
    result.size = await page.evaluate(() => ({ w: outerWidth, h: outerHeight }))
    await page.screenshot({ path: `${OUT}/tauri-04-restored.png` })
    result.ok = result.restored === true
  }
  await browser.close()
} catch (e) {
  result.error = String((e && e.stack) || e)
}
process.stdout.write('\nOSWL07_JSON ' + JSON.stringify(result) + '\n')
process.exit(result.ok ? 0 : 1)
