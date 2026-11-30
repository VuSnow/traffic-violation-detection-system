// Screenshots of the review web app for the report, driven through the system Firefox (snap) with WebDriver BiDi.
// Usage: TQ_PASS=... CB_PASS=... node shoot.mjs <step>
// Each step saves PNGs into docs/report/latex/figures/. Authority and officer use separate Firefox profiles.
import puppeteer from 'puppeteer-core'
import { mkdirSync } from 'node:fs'
import { homedir } from 'node:os'
import { join } from 'node:path'

const BASE = 'http://localhost:5173'
const OUT = '/home/vusnow/workspace/personal/traffic-violation-detection-system/docs/report/latex/figures'
const VIDEO = '/home/vusnow/workspace/personal/traffic-violation-detection-system/data/traffic_video_modified.mp4'
const CAMERA_NAME = 'Camera nút giao Trần Phú'
// The snap's own folder: a snap Firefox cannot read a profile under /tmp or in a hidden folder of the home.
const PROFILES = join(homedir(), 'snap/firefox/common')
mkdirSync(OUT, { recursive: true })

// Wide enough for every table; 1.5x pixels so the figures stay sharp in print.
const W = 1920
const H = 1080
const DSF = 1.5

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function open(who) {
  const userDataDir = join(PROFILES, `tvd-shots-${who}`)
  mkdirSync(userDataDir, { recursive: true })
  const browser = await puppeteer.launch({
    browser: 'firefox',
    executablePath: '/snap/bin/firefox',
    headless: true,
    userDataDir,
    defaultViewport: { width: W, height: H, deviceScaleFactor: DSF },
    protocolTimeout: 180_000,
  })
  const page = await browser.newPage()
  await page.setViewport({ width: W, height: H, deviceScaleFactor: DSF })
  return { browser, page }
}

async function settle(page, ms = 1200) {
  await page.waitForNetworkIdle({ idleTime: 800, timeout: 30_000 }).catch(() => {})
  await page.addStyleTag({ content: 'html { scrollbar-width: none !important; }' }).catch(() => {})
  await sleep(ms)
}

async function go(page, path) {
  await page.goto(`${BASE}${path}`, { waitUntil: 'load' })
  await settle(page)
}

// A tall page is shot by making the window as tall as the page, so the fixed sidebar reaches the bottom.
async function shot(page, name, tall = false) {
  const path = join(OUT, `${name}.png`)
  if (tall) {
    const h = await page.evaluate(() => Math.max(document.documentElement.scrollHeight, document.body.scrollHeight))
    await page.setViewport({ width: W, height: Math.max(H, Math.ceil(h)), deviceScaleFactor: DSF })
    await sleep(700)
  }
  await page.screenshot({ path })
  if (tall) await page.setViewport({ width: W, height: H, deviceScaleFactor: DSF })
  console.log('saved', name, tall ? '(tall)' : '')
}

async function login(page, username, password) {
  await go(page, '/login')
  if (!page.url().includes('/login')) return // the profile still has a session
  await page.type('input[id$="username"]', username)
  await page.type('input[id$="password"]', password)
  await page.click('button[type="submit"]')
  await page.waitForFunction(() => !location.pathname.startsWith('/login'), { timeout: 20_000 })
  await settle(page)
}

async function clickButton(page, text) {
  const handles = await page.$$('button')
  for (const h of handles) {
    const t = (await h.evaluate((el) => el.textContent ?? '')).trim()
    const visible = await h.evaluate((el) => !!(el.offsetWidth || el.offsetHeight))
    if (t === text && visible) {
      await h.click()
      return
    }
  }
  throw new Error(`no visible button "${text}"`)
}

// Shows a frame of every evidence clip instead of a black box: seek a little into the video.
async function showClipFrames(page, seconds = 1.5) {
  await page.evaluate(async (s) => {
    const videos = [...document.querySelectorAll('video')]
    await Promise.all(videos.map((v) => new Promise((resolve) => {
      const done = () => resolve()
      v.muted = true
      v.addEventListener('seeked', done, { once: true })
      const seek = () => { v.currentTime = Math.min(s, (v.duration || s) / 2) }
      if (v.readyState >= 1) seek(); else v.addEventListener('loadedmetadata', seek, { once: true })
      setTimeout(done, 8000)
    })))
  }, seconds)
  await sleep(800)
}

const steps = {
  // Pages that only read: dashboard, cameras, lists, an issued decision.
  async overview() {
    const { browser, page } = await open('tq')
    try {
      await login(page, 'truongphong', process.env.TQ_PASS)
      await go(page, '/'); await shot(page, 'gd_tong_quan_tq', true)
      await go(page, '/cameras'); await shot(page, 'gd_camera')
      await go(page, '/cases'); await shot(page, 'gd_truong_hop_ds', true)
      await go(page, '/segments'); await shot(page, 'gd_video_ds')
      await go(page, '/decisions'); await shot(page, 'gd_quyet_dinh_ds')
    } finally { await browser.close() }
  },

  // Send the real test video through the camera simulator, then follow it while it is processed.
  async upload() {
    const { browser, page } = await open('tq')
    try {
      await login(page, 'truongphong', process.env.TQ_PASS)
      await go(page, '/simulator')
      await page.click('input[id$="camera_id"]')
      await sleep(500)
      await page.click(`.ant-select-item-option[title="${CAMERA_NAME}"]`)
      await sleep(300)
      const input = await page.$('input[type="file"]')
      await input.uploadFile(VIDEO)
      await sleep(800)
      await shot(page, 'gd_gia_lap_camera')
      await clickButton(page, 'Gửi video')
      await page.waitForSelector('.ant-alert-success', { timeout: 300_000 })
      await settle(page)
      await shot(page, 'gd_gia_lap_camera_xong')
      const href = await page.$eval('.ant-alert-success a', (a) => a.getAttribute('href'))
      console.log('segment page', href)
      // The list while the video is processed: wait for a progress bar past 15%.
      await go(page, '/segments')
      const deadline = Date.now() + 240_000
      for (;;) {
        const pct = await page.evaluate(() => {
          const el = document.querySelector('.ant-progress [aria-valuenow], .ant-progress-text')
          const v = el?.getAttribute?.('aria-valuenow') ?? el?.textContent
          return v ? parseFloat(v) : null
        })
        if (pct !== null && pct >= 15 && pct <= 90) break
        if (Date.now() > deadline) { console.log('no progress bar seen'); break }
        await sleep(2000)
      }
      await sleep(500)
      await shot(page, 'gd_video_dang_xu_ly')
      // Then wait for the result and show the segment's page.
      const end = Date.now() + 600_000
      for (;;) {
        await go(page, href)
        const text = await page.evaluate(() => document.body.innerText)
        if (text.includes('Hoàn tất') || text.includes('Lỗi')) break
        if (Date.now() > end) { console.log('still processing'); break }
        await sleep(10_000)
      }
      await showClipFrames(page, 20)
      await shot(page, 'gd_video_chi_tiet', true)
    } finally { await browser.close() }
  },

  // A short video (no violations in it) sent only to show the list while a video is being processed.
  async processing() {
    const { browser, page } = await open('tq')
    try {
      await login(page, 'truongphong', process.env.TQ_PASS)
      await go(page, '/simulator')
      await page.click('input[id$="camera_id"]')
      await sleep(500)
      await page.click('.ant-select-item-option[title="Camera đường Võ Văn Kiệt"]')
      await sleep(300)
      const input = await page.$('input[type="file"]')
      await input.uploadFile('/home/vusnow/workspace/personal/traffic-violation-detection-system/data/video-test.mp4')
      await sleep(800)
      await clickButton(page, 'Gửi video')
      await page.waitForSelector('.ant-alert-success', { timeout: 300_000 })
      const href = await page.$eval('.ant-alert-success a', (a) => a.getAttribute('href'))
      console.log('segment page', href)
      await go(page, '/segments')
      const deadline = Date.now() + 400_000
      let pct = null
      for (;;) {
        pct = await page.evaluate(() => {
          const el = document.querySelector('[role="progressbar"][aria-valuenow], .ant-progress[aria-valuenow]')
          return el ? parseFloat(el.getAttribute('aria-valuenow')) : null
        })
        if (pct !== null && pct >= 25 && pct <= 85) break
        if (Date.now() > deadline) { console.log('no progress seen, last', pct); break }
        await sleep(1500)
      }
      console.log('progress', pct)
      await sleep(300)
      await shot(page, 'gd_video_dang_xu_ly')
    } finally { await browser.close() }
  },

  // A pending case with its evidence; then confirm case 7, look its owner up, and issue a decision.
  async review() {
    const pending = process.env.PENDING_CASE ?? '8'
    const confirm = process.env.CONFIRM_CASE ?? '7'
    const { browser, page } = await open('tq')
    try {
      await login(page, 'truongphong', process.env.TQ_PASS)
      await go(page, `/cases/${pending}`)
      await showClipFrames(page)
      await shot(page, 'gd_truong_hop_cho_duyet', true)

      await go(page, `/cases/${confirm}`)
      await showClipFrames(page)
      await clickButton(page, 'Xác nhận')
      await page.waitForFunction(() => document.body.innerText.includes('Chủ phương tiện') || document.body.innerText.includes('Không tìm thấy chủ phương tiện'), { timeout: 30_000 })
      await settle(page)
      await showClipFrames(page)
      await shot(page, 'gd_truong_hop_da_xac_nhan', true)

      await clickButton(page, 'Lập quyết định xử phạt')
      await page.waitForSelector('.ant-modal', { visible: true })
      await settle(page, 800)
      await shot(page, 'gd_lap_quyet_dinh')
      await clickButton(page, 'Ban hành quyết định')
      await page.waitForFunction(() => document.body.innerText.includes('QĐ-XPHC'), { timeout: 30_000 })
      await settle(page)
      await shot(page, 'gd_truong_hop_da_ra_quyet_dinh', true)

      await go(page, '/decisions'); await shot(page, 'gd_quyet_dinh_ds')
      const link = await page.$eval('table tbody a[href^="/decisions/"]', (a) => a.getAttribute('href'))
      await go(page, link)
      await shot(page, 'gd_quyet_dinh', true)
      await go(page, '/'); await shot(page, 'gd_tong_quan_tq', true)
    } finally { await browser.close() }
  },

  // The officer: the same pages without owner data, decisions or the simulator.
  async officer() {
    const decided = process.env.CONFIRM_CASE ?? '7'
    const { browser, page } = await open('cb')
    try {
      await login(page, 'canbo', process.env.CB_PASS)
      await go(page, '/'); await shot(page, 'gd_tong_quan_cb', true)
      await go(page, `/cases/${decided}`)
      await showClipFrames(page)
      await shot(page, 'gd_truong_hop_can_bo', true)
    } finally { await browser.close() }
  },
}

const step = process.argv[2]
if (!steps[step]) {
  console.error('steps:', Object.keys(steps).join(', '))
  process.exit(2)
}
await steps[step]()
