// Run with Playwright available and VITE_CLIPFORGE=1 npm run build in dashboard.
// API responses are fixtures at the browser boundary. No worker or real media needed.
const { test, before, after } = require('node:test')
const { strict: assert } = require('node:assert')
const { chromium } = require('playwright')

let server, browser, url
before(async () => {
  const { preview } = await import('vite')
  server = await preview({ preview: { host: '127.0.0.1', port: 4193 } })
  url = server.resolvedUrls.local[0] + 'clipforge.html'
  browser = await chromium.launch()
})
after(async () => {
  await browser?.close()
  server?.httpServer.close()
})
async function studio(t, projects = []) {
  const page = await browser.newPage()
  t.after(() => page.close())
  page.setDefaultTimeout(3000)
  await page.route('**/api/config', route => route.fulfill({ json: { localLlm: { model: 'test-model:local' } } }))
  await page.route('**/api/clipforge/projects', route => route.fulfill({ json: projects }))
  await page.goto(url)
  return page
}

test('the creator must authorise an upload and can correct rejected media', async t => {
  const page = await studio(t)
  await page.getByText(/test-model:local ranks passages/).waitFor()
  const submit = page.getByRole('button', { name: 'Generate clips' })
  await page.getByLabel('Source video').setInputFiles({
    name: 'interview.mp4', mimeType: 'video/mp4', buffer: Buffer.from('invalid'),
  })
  await page.getByLabel('Project name').fill('Episode 1')
  await page.getByLabel('Rights basis').selectOption('own')
  assert(await submit.isDisabled())
  await page.getByLabel(/I confirm/).check()
  await page.route('**/api/process', route => route.fulfill({
    status: 400, json: { detail: 'No audio track found.' },
  }))
  const request = page.waitForRequest('**/api/process')
  await submit.click()
  const upload = await request
  const body = await new Response(upload.postDataBuffer(), {
    headers: { 'Content-Type': upload.headers()['content-type'] },
  }).formData()
  assert.equal(body.get('project_name'), 'Episode 1')
  assert.equal(body.get('acknowledged'), 'true')
  assert.equal(body.get('output_format'), 'vertical')
  assert.equal(body.get('file').name, 'interview.mp4')
  await page.getByText('No audio track found.').waitFor()
  assert(await submit.isEnabled())
})

test('a submitted project survives reload and reports actual clip progress on a phone', async t => {
  const projects = []
  const page = await studio(t, projects)
  await page.setViewportSize({ width: 360, height: 780 })
  const job = { job_id: 'episode', project_name: 'Episode 2', created_at: 1700000000, status: 'processing', rights_basis: 'own' }
  await page.route('**/api/process', route => {
    projects.push(job)
    return route.fulfill({ json: job })
  })
  await page.route('**/api/status/episode', route => route.fulfill({
    json: { status: 'processing', logs: ['Found 3 clips', 'Clip 1 ready'] },
  }))
  await page.getByLabel('Source video').setInputFiles({
    name: 'interview.mp4', mimeType: 'video/mp4', buffer: Buffer.from('video'),
  })
  await page.getByLabel('Project name').fill('Episode 2')
  await page.getByLabel('Rights basis').selectOption('own')
  await page.getByLabel(/I confirm/).check()
  const fits = () => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)
  assert(await fits())
  await page.getByRole('button', { name: 'Generate clips' }).click()
  await page.getByRole('heading', { name: 'Episode 2' }).waitFor()
  await page.reload()
  await page.getByText('1 of 3 clips ready').waitFor()
  assert(await fits())
})

test('a failed project can be retried and deletion requires confirmation', async t => {
  const job = {
    job_id: 'episode', project_name: 'Episode 3', created_at: 1700000000, status: 'failed',
    rights_basis: 'own', error: 'Start Ollama and try again.',
  }
  const projects = [job]
  const page = await studio(t, projects)
  await page.route('**/api/status/episode', route => route.fulfill({ json: { status: job.status } }))
  await page.route('**/api/clipforge/projects/episode/retry', route => {
    job.status = 'completed'
    return route.fulfill({ json: job })
  })
  await page.route('**/api/clipforge/projects/episode', route => {
    if (route.request().method() === 'DELETE') projects.pop()
    return route.fulfill({ json: job })
  })
  await page.getByRole('link', { name: /Episode 3/ }).click()
  await page.getByText(job.error).waitFor()
  await page.getByRole('button', { name: 'Retry' }).click()
  await page.getByText('completed', { exact: true }).waitFor()
  const remove = page.getByRole('button', { name: 'Delete project' })
  page.once('dialog', d => d.dismiss())
  await remove.click()
  assert.equal(projects.length, 1)
  page.once('dialog', d => d.accept())
  await remove.click()
  await page.getByText(/Your recordings and generated clips/).waitFor()
  assert.equal(projects.length, 0)
})

test('keyboard users can jump to saved projects and recover an interrupted job', async t => {
  const page = await studio(t, [{
    job_id: 'episode', project_name: 'Episode 4', created_at: 1700000000, status: 'failed',
    rights_basis: 'own', error: 'Processing was interrupted.',
  }])
  await page.route('**/api/status/episode', route => route.fulfill({ status: 404, json: { detail: 'Not found' } }))
  const jump = page.getByRole('button', { name: 'Projects' })
  await jump.focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await page.keyboard.press('Enter')
  await page.getByText('Processing was interrupted.').waitFor()
  assert(await page.getByRole('button', { name: 'Retry' }).isEnabled())
})

test('review opens the burned hook as editable text and exports selected clips', async t => {
  const job = { job_id: 'episode', project_name: 'Episode 5', status: 'completed', created_at: 1700000000 }
  const page = await studio(t, [job])
  await page.route("**/videos/episode/first.mp4", route => route.fulfill({ status: 204 }))
  const clip = { start: 0, end: 15, predicted_score: 9, video_url: '/videos/episode/first.mp4',
    video_title_for_youtube_short: 'A new garden', auto_hook: { text: 'Start with the soil' } }
  await page.route('**/api/status/episode', route => route.fulfill({
    json: { ...job, result: { clips: [clip, { deleted: true }] } },
  }))
  await page.getByRole('link', { name: /Episode 5/ }).click()
  await page.getByText('Model estimate 9/100').waitFor()
  await page.getByRole('button', { name: /select all/i }).click()
  assert.equal(await page.getByRole('link', { name: /download zip/i }).getAttribute('href'),
    '/api/clipforge/projects/episode/export?indices=0')
  await page.getByRole('button', { name: /^hook$/i }).click()
  assert.equal(await page.getByPlaceholder(/Enter text/).inputValue(), 'Start with the soil')
})

test('YouTube import is explicit, needs download permission and never sends an upload', async t => {
  const page = await studio(t)
  await page.setViewportSize({ width: 360, height: 800 })
  await page.getByRole('button', { name: 'YouTube' }).click()
  const link = page.getByLabel('YouTube video URL')
  await link.fill('https://youtu.be/abcd1234XYZ')
  await page.getByLabel('Project name').fill('From my channel')
  await page.getByLabel('Rights basis').selectOption('own')
  const submit = page.getByRole('button', { name: 'Generate clips' })
  assert(await submit.isDisabled())
  const permission = page.getByRole('checkbox', { name: /I confirm.*download/ })
  await permission.check()
  await link.fill('https://youtu.be/1234abcdXYZ')
  assert(await submit.isDisabled())
  await permission.check()
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  await page.route('**/api/process', route => route.fulfill({
    status: 422, json: { detail: 'Could not import this video.' },
  }))
  const sent = page.waitForRequest('**/api/process')
  await submit.click()
  const req = await sent
  const body = await new Response(req.postDataBuffer(), {
    headers: { 'Content-Type': req.headers()['content-type'] },
  }).formData()
  assert.equal(body.get('youtube_url'), 'https://youtu.be/1234abcdXYZ')
  assert.equal(body.get('download_allowed'), 'true')
  assert.equal(body.get('acknowledged'), 'true')
  assert(!body.has('file') && !body.has('reference_url') && !body.has('url'))
  await page.getByText('Could not import this video.').waitFor()
  await page.getByRole('button', { name: 'Upload file' }).click()
  assert(await page.getByLabel('Source video').isVisible())
  assert(!(await page.getByLabel(/I confirm/).isChecked()))
})

test('gaming and esports keep their own brief and expose the game layout', async t => {
  const page = await studio(t)
  const profile = page.getByLabel('Content profile')
  await profile.selectOption('esports')
  const brief = page.getByLabel('What should ClipForge look for?')
  assert.match(await brief.inputValue(), /draft/)
  await brief.fill('Find every Baron fight')
  await page.getByLabel('Game or niche').selectOption('league')
  await page.getByLabel('Gaming layout').selectOption('screen')
  await profile.selectOption('podcast')
  assert.equal(await page.getByLabel('Gaming layout').count(), 0)
  assert.match(await brief.inputValue(), /podcast/)
  await profile.selectOption('esports')
  assert.equal(await brief.inputValue(), 'Find every Baron fight')
  await page.getByLabel('Names and terms').fill('Zeus, Gumayusi')
  await page.getByRole('button', { name: 'YouTube' }).click()
  await page.getByLabel('YouTube video URL').fill('https://youtu.be/abcd1234XYZ')
  await page.getByLabel('Project name').fill('Match')
  await page.getByLabel('Rights basis').selectOption('permission')
  await page.getByLabel(/I confirm/).check()
  await page.route('**/api/process', route => route.fulfill({ status: 400, json: { detail: 'Fixture' } }))
  const request = page.waitForRequest('**/api/process')
  await page.getByRole('button', { name: 'Generate clips' }).click()
  const upload = await request
  const body = await new Response(upload.postDataBuffer(), {
    headers: { 'Content-Type': upload.headers()['content-type'] },
  }).formData()
  assert.equal(body.get('profile'), 'esports')
  assert.equal(body.get('game'), 'league')
  assert.equal(body.get('game_layout'), 'screen')
  assert.equal(body.get('vocabulary'), 'Zeus, Gumayusi')
})

test('reuse a niche vocabulary and brief without copying the old permissions or recording', async t => {
  const page = await studio(t, [{ job_id: 'prior', project_name: 'T1 review', status: 'completed',
    profile: 'esports', game: 'league', game_layout: 'screen', vocabulary: 'Gumayusi',
    instructions: 'Pick the lane swaps', acknowledged: true, rights_basis: 'own', created_at: 1700000000 }])
  await page.getByLabel('Reuse a profile').selectOption('prior')
  assert.equal(await page.getByLabel('Content profile').inputValue(), 'esports')
  assert.equal(await page.getByLabel('Names and terms').inputValue(), 'Gumayusi')
  assert.equal(await page.getByLabel('What should ClipForge look for?').inputValue(), 'Pick the lane swaps')
  assert.equal(await page.getByLabel('Gaming layout').inputValue(), 'screen')
  assert.equal(await page.getByLabel('Rights basis').inputValue(), '')
  assert.equal(await page.getByLabel('Project name').inputValue(), '')
  assert.equal(await page.getByLabel(/I confirm/).isChecked(), false)
})

test('YouTube report supports manual upload, editing, copy and a text download', async t => {
  const job = { job_id: 'episode', project_name: 'My match', status: 'completed', created_at: 1700000000 }
  const page = await studio(t, [job])
  await page.evaluate(() => { navigator.clipboard.writeText = async value => { window.copiedText = value } })
  await page.setViewportSize({ width: 390, height: 900 })
  const clip = { start: 5, end: 27, video_url: '/videos/episode/first.mp4', video_title_for_youtube_short: 'Game' }
  await page.route('**/videos/episode/first.mp4', route => route.fulfill({ status: 204 }))
  await page.route('**/api/status/episode', route => route.fulfill({ json: { ...job, result: { clips: [clip] } } }))
  let saved
  await page.route('**/clips/0/youtube', route => {
    if (route.request().method() === 'PUT') saved = { ...route.request().postDataJSON(), method: 'saved' }
    return route.fulfill({ json: saved || { title: 'The fight', description: 'Watch the flank.', tags: ['G2', 'League of Legends'], revision: 'v1', method: 'model' } })
  })
  await page.getByRole('link', { name: /My match/ }).click()
  await page.getByRole('button', { name: 'YouTube report' }).click()
  await page.getByLabel('YouTube title').fill('Why did Caps turn?')
  await page.getByRole('button', { name: 'Copy title' }).click()
  assert.equal(await page.evaluate(() => window.copiedText), 'Why did Caps turn?')
  await page.getByRole('button', { name: 'Save report' }).click()
  await page.getByText('Saved on this Mac').waitFor()
  assert.deepEqual(saved.tags, ['G2', 'League of Legends'])
  const download = page.waitForEvent('download')
  await page.getByRole('link', { name: 'Download TXT' }).click()
  const file = await download
  const body = require('node:fs').readFileSync(await file.path(), 'utf8')
  for (const text of ['Why did Caps turn?', 'Watch the flank.', 'G2, League of Legends']) assert.ok(body.includes(text))
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false)
})
