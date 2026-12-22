import { useEffect, useState } from 'react'
import { Monitor, Upload, Youtube, Film, ArrowRight, SlidersHorizontal, FileVideo2, ArrowLeft, ChevronRight, RefreshCw, Loader2, Trash2, FolderOpen } from 'lucide-react'
import { useAuth } from './contexts/AuthContext'
import { apiJson } from './lib/api'
import ClipReview from './components/ClipReview'
import { clipProgress, MAX_CLIPS_PER_VIDEO } from './lib/clipProgress'

const rights = {
  own: 'I own the recording',
  permission: 'I have explicit permission',
  public_domain: 'Public domain',
  other: 'Other lawful basis',
}

const profiles = {
  gaming: ['Gaming', 'Find standout plays and genuine reactions. Include the build-up, the action and what happens next. Skip downtime and promos.'],
  esports: ['Esports analysis', 'Find decisive draft choices, predictions or teamfights. Keep the reasoning and the consequence together. Skip introductions and ads.'],
  podcast: ['Podcast', 'Find self-contained podcast moments with a strong opening. Keep enough context to understand the speaker and end on a complete thought.'],
  education: ['Educational', 'Choose one practical lesson per clip. Keep the example and the result together.'],
  entertainment: ['Entertainment', 'Keep the setup, surprise and reaction together. End after the punchline.'],
  custom: ['Custom', ''],
}
const layouts = {
  auto: 'Auto · detect facecams', screen: 'Full game only',
  'top-left': 'Camera at top left', 'top-right': 'Camera at top right',
  'bottom-left': 'Camera at bottom left', 'bottom-right': 'Camera at bottom right',
}

function LayoutPreview({ layout }) {
  const corner = layout !== 'auto' && layout !== 'screen'
  return <svg viewBox="0 0 54 96" width="48" height="86" aria-hidden="true" className="shrink-0 text-brass">
    <rect x="1" y="1" width="52" height="94" rx="6" stroke="currentColor" fill="none" opacity=".55"/>
    {layout !== 'screen' && <g opacity=".8">
      <rect x="5" y="5" width="44" height="22" rx="3" fill="currentColor" opacity=".2"/>
      <circle cx="27" cy="14" r="4" fill="currentColor"/>
      <path d="M19 24q8-11 16 0" fill="currentColor"/>
    </g>}
    <g transform={layout === 'screen' ? 'translate(0 -7)' : undefined}>
      <rect x="4" y="37" width="46" height="26" rx="2" fill="currentColor" opacity=".18"/>
      <path d="M8 59V41H46ZM8 59H46V41" fill="none" stroke="currentColor" opacity=".8"/>
      {corner && <rect x={layout.endsWith('left') ? 4 : 37} y={layout.startsWith('top') ? 37 : 55} width="13" height="8" fill="currentColor"/>}
    </g>
    <path d="M12 75h30M18 80h18" stroke="currentColor" strokeWidth="2"/>
  </svg>
}

function NewProject({ onCreated, projects }) {
  const { localLlm } = useAuth()
  const [youtube, setYoutube] = useState(false)
  const [link, setLink] = useState('')
  const [file, setFile] = useState(null)
  const [profile, setProfile] = useState('gaming')
  const [game, setGame] = useState('league')
  const [layout, setLayout] = useState('auto')
  const [drafts, setDrafts] = useState({})
  const gaming = ['gaming', 'esports'].includes(profile)
  const draft = drafts[profile] || {}
  const update = fields => setDrafts(old => ({ ...old, [profile]: { ...old[profile], ...fields } }))
  const hasSource = youtube ? Boolean(link.trim()) : Boolean(file)
  const [confirmed, setConfirmed] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [submission, setSubmission] = useState(() => crypto.randomUUID())

  const saved = projects?.filter(item => Object.hasOwn(profiles, item.profile)) || []

  function reuse(id) {
    const item = saved.find(project => project.job_id === id)
    if (!item) return
    setProfile(item.profile)
    if (['gaming', 'esports'].includes(item.profile)) {
      setGame(item.game)
      setLayout(item.game_layout)
    }
    setDrafts(old => ({ ...old, [item.profile]: { brief: item.instructions, vocabulary: item.vocabulary } }))
  }

  function selectSource(useYoutube) {
    if (useYoutube === youtube) return
    setYoutube(useYoutube)
    setFile(null)
    setConfirmed(false)
    setSubmission(crypto.randomUUID())
    setError('')
  }

  async function submit(event) {
    event.preventDefault()
    if (pending || !confirmed || !hasSource) return
    const body = new FormData(event.currentTarget)
    if (youtube) {
      body.set('youtube_url', link.trim())
      body.set('download_allowed', 'true')
    } else {
      body.set('file', file)
    }
    body.set('submission_id', submission)
    body.set('output_format', 'vertical')
    for (const key of ['captions', 'auto_hook']) body.set(key, String(body.has(key)))
    if (Number(body.get('clip_max_seconds')) < Number(body.get('clip_min_seconds')) + 5) {
      setError('Choose a maximum at least 5 seconds longer than the minimum.')
      return
    }
    setPending(true)
    setError('')
    try {
      const job = await apiJson('/api/process', { method: 'POST', body })
      onCreated(job.job_id)
    } catch (e) {
      setError(e.detail || 'Could not start this project. Check the local server and try again.')
    } finally {
      setPending(false)
    }
  }

  return (
    <form onSubmit={submit} className="text-sm" onChange={() => setSubmission(crypto.randomUUID())}>
      <h1 className="text-2xl font-display lowercase text-ink mb-6">New project</h1>
      <fieldset disabled={pending} className="card grid md:grid-cols-[1.15fr_1fr] min-w-0">
        <div className="p-5 sm:p-7 space-y-5 min-w-0">
          <h2 className="flex items-center gap-2 font-semibold text-base text-ink"><Film className="text-brass" size={18}/>Source video</h2>
          <div className="flex gap-1 rounded-card border border-rule p-1" role="group" aria-label="Video source">
            {[[false, 'Upload file', Upload], [true, 'YouTube', Youtube]].map(([mode, label, Icon]) => (
              <button type="button" key={label} aria-pressed={youtube === mode}
                onClick={() => selectSource(mode)}
                className={'flex flex-1 items-center justify-center gap-2 rounded-card py-2 text-sm font-medium ' +
                  (youtube === mode ? 'bg-brass/15 text-ink' : 'text-muted hover:text-ink hover:bg-brass/5')}>
                <Icon size={16}/>{label}
              </button>
            ))}
          </div>
          {youtube ? (
            <div className="space-y-2">
              <label className="block">YouTube video URL
                <input type="url" required maxLength={2048} className="input-field mt-2"
                  placeholder="https://youtu.be/…" aria-describedby="import-help" value={link}
                  onChange={event => {
                    setLink(event.target.value)
                    setConfirmed(false)
                    setError('')
                  }}/>
              </label>
              <p id="import-help" className="text-muted text-xs leading-relaxed">
                Paste one video you’re allowed to download. ClipForge contacts YouTube when you generate clips and saves a local copy. No sign-in, playlists or live streams.
              </p>
              <p className="text-muted text-xs">{gaming ? 'Gameplay or commentary' : 'With speech'} · 45 seconds minimum · 2 GB maximum</p>
            </div>
          ) : (
            <label className="relative flex flex-col items-center justify-center gap-2 py-7 px-4 rounded-card border border-dashed border-brass/50 bg-brass/5 hover:bg-brass/10 focus-within:ring-2 ring-brass">
              <input type="file" aria-label="Source video" accept="video/*" required
                className="absolute inset-0 w-full h-full cursor-pointer opacity-0"
                onChange={event => {
                  setFile(event.target.files[0])
                  setConfirmed(false)
                  setError('')
                }}/>
              {file ? <FileVideo2 className="text-brass"/> : <Upload className="text-brass"/>}
              <strong className="truncate max-w-full font-medium text-ink">{file?.name || 'Drop a video here or browse files'}</strong>
              <span className="text-muted text-xs">{file ? (file.size / 1048576).toFixed(1) + ' MB · Click to replace' : 'With audio · 45 seconds minimum · 2 GB maximum'}</span>
            </label>
          )}
          <label className="block">Project name
            <input required name="project_name" pattern=".*\S.*" maxLength={120} className="input-field mt-2" placeholder="e.g. Studio interview, episode 12"/>
          </label>
          <label className="block">Rights basis
            <select required name="rights_basis" className="input-field mt-2" defaultValue="">
              <option value="" disabled>Choose your basis</option>
              {Object.entries(rights).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
            </select>
          </label>
          <label className="block">Content profile
            <select className="input-field mt-2" name="profile" value={profile} onChange={e => setProfile(e.target.value)}>
              {Object.entries(profiles).map(([id, [label]]) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>
          {gaming && <label className="block">Game or niche
            <select className="input-field mt-2" name="game" value={game} onChange={e => setGame(e.target.value)}>
              <option value="league">League of Legends</option>
              <option value="general">Other games</option>
            </select>
          </label>}
          <label className="block">Names and terms <span className="text-muted">(optional)</span>
            <input name="vocabulary" className="input-field mt-2" maxLength={400} value={draft.vocabulary || ''}
              onChange={e => update({ vocabulary: e.target.value })}
              placeholder={gaming && game === 'league' ? 'e.g. HLE, Oner, Gumayusi, Pyke' : 'Names, abbreviations, specialist terms'}/>
            <span className="text-muted block text-xs mt-2">{gaming && game === 'league' ? 'League terms included. Separate names with commas. Use Silas=Sylas to fix a spelling.' : 'Separate hints with commas. Use old=new for single-word corrections.'}</span>
          </label>
          <details>
            <summary className="cursor-pointer hover:text-brass">Source details{!youtube && ' & reference'} <span className="text-muted">(optional)</span></summary>
            <div className="mt-4 space-y-3">
              <label className="block">Creator<input className="input-field mt-1" name="creator" maxLength={200}/></label>
              <label className="block">Description<textarea className="input-field mt-1" name="description" maxLength={2000}/></label>
              {!youtube && <>
                <label className="block">YouTube reference URL<input type="url" name="reference_url" maxLength={2048} className="input-field mt-1" aria-describedby="reference-help"/></label>
                <p id="reference-help" className="text-xs text-muted">Saved for reference only. To import a video from a link, choose YouTube above.</p>
              </>}
              <label className="block">Rights notes or evidence<textarea name="notes" className="input-field mt-1" maxLength={2000}/></label>
            </div>
          </details>
        </div>
        <div className="min-w-0 p-5 sm:p-7 border-rule border-t md:border-t-0 md:border-l space-y-5">
          <h2 className="flex items-center gap-2 font-semibold text-base text-ink"><SlidersHorizontal className="text-brass" size={18}/>Clip settings<span className="ml-auto readout">9:16 vertical</span></h2>
          {saved.length > 0 && <label className="block">Reuse a profile <span className="text-muted">(optional)</span>
            <select className="input-field mt-2" value="" onChange={e => reuse(e.target.value)}>
              <option value="" disabled>Copy a previous brief, layout and terms…</option>
              {saved.map(item => <option value={item.job_id} key={item.job_id}>{profiles[item.profile][0]} · {item.project_name}</option>)}
            </select>
          </label>}
          <div className="grid grid-cols-3 gap-3">
            <label>Target clips<input className="input-field mt-2" type="number" required name="target_clips" min={1} max={MAX_CLIPS_PER_VIDEO} defaultValue={3}/></label>
            <label>Min (sec)<input className="input-field mt-2" type="number" required name="clip_min_seconds" min={5} max={175} defaultValue={20}/></label>
            <label>Max (sec)<input className="input-field mt-2" type="number" required name="clip_max_seconds" min={10} max={180} defaultValue={45}/></label>
          </div>
          {gaming && <div className="flex gap-4 items-center border-y border-rule py-4">
            <LayoutPreview layout={layout}/>
            <label className="block flex-1 min-w-0">Gaming layout
              <select name="game_layout" className="input-field mt-2" value={layout} onChange={e => setLayout(e.target.value)}>
                {Object.entries(layouts).map(([id, label]) => <option key={id} value={id}>{label}</option>)}
              </select>
              <span className="text-muted text-xs block mt-2">{layout === 'auto' ? 'Up to two facecams above the full game. No facecam found? The full screen stays visible.' : layout === 'screen' ? 'Keep the whole game, including the HUD and minimap.' : 'Enlarge the selected corner above the full game.'}</span>
            </label>
          </div>}
          <label className="block">What should ClipForge look for?
            <textarea name="instructions" maxLength={500} required={profile === 'custom'} rows={4} className="input-field mt-2"
              placeholder="Describe the moments you want to keep." value={draft.brief ?? profiles[profile][1]}
              onChange={e => update({ brief: e.target.value })}/>
          </label>
          <div className="flex flex-wrap gap-x-6 gap-y-3">
            <label className="flex items-center gap-2"><input className="size-4 accent-brass" type="checkbox" name="captions" defaultChecked/>Captions</label>
            <label className="flex items-center gap-2"><input className="size-4 accent-brass" type="checkbox" name="auto_hook" defaultChecked/>Auto hook</label>
          </div>
          <p className="text-muted leading-relaxed text-xs">Whisper transcribes your audio. {localLlm?.model || 'Ollama'} ranks passages on this Mac. {gaming ? 'Game profiles also check frames, on-screen text, motion and sound peaks.' : 'Cut times follow the spoken words.'}</p>
        </div>
        <div className="md:col-span-2 p-5 sm:px-7 border-t border-rule flex flex-wrap items-center justify-between gap-5">
          <label className="flex gap-3 items-start max-w-xl">
            <input required type="checkbox" name="acknowledged" value="true" checked={confirmed} onChange={e => setConfirmed(e.target.checked)} className="size-4 shrink-0 mt-0.5 accent-brass"/>
            {youtube
              ? 'I confirm I’m allowed to download this video from YouTube under the applicable terms and have the rights to process, edit and export it.'
              : 'I confirm I have the rights to upload, process, edit and export this video. I’m responsible for complying with copyright law and applicable platform terms.'}
          </label>
          <button type="submit" className="btn-primary w-full sm:w-auto" disabled={!confirmed || !hasSource || pending}>
            {pending ? (youtube ? 'Importing…' : 'Uploading…') : 'Generate clips'}<ArrowRight size={16}/>
          </button>
          {pending && youtube && <p role="status" className="text-muted w-full">Downloading and checking the video. Keep this tab open until the project starts.</p>}
          {error && <p role="alert" className="text-danger w-full">{error}</p>}
        </div>
      </fieldset>
    </form>
  )
}

const projectsUrl = '/api/clipforge/projects'
const active = status => !['failed', 'completed'].includes(status)
const date = value => new Date(value * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })

function JobState({ status }) {
  const style = status === 'completed' ? 'badge-ok' : status === 'failed' ? 'badge-danger' : 'badge-brass'
  return <span className={style}>{status}</span>
}

function ProjectHistory({ projects }) {
  return (
    <section>
      <h2 id="projects" tabIndex={-1} className="text-2xl lowercase font-display text-ink border-b border-rule pb-3">Projects</h2>
      {!projects ? <p role="status" className="py-4 text-muted">Loading projects…</p>
        : !projects.length && <p className="py-4 text-muted text-sm">Your recordings and generated clips will appear here.</p>}
      {projects?.map(item => (
        <a key={item.job_id} href={'#' + item.job_id} className="flex items-center gap-3 sm:gap-6 py-4 border-b border-rule group">
          <Film size={20} className="text-muted hidden sm:block"/>
          <div className="flex-1 min-w-0">
            <h3 className="font-medium truncate group-hover:text-brass">{item.project_name}</h3>
            <p className="text-xs text-muted mt-1">{profiles[item.profile]?.[0] || 'Podcast'} · {date(item.created_at)}</p>
          </div>
          <JobState status={item.status}/>
          <ChevronRight className="group-hover:text-brass" size={16}/>
        </a>
      ))}
    </section>
  )
}

function Processing({ data }) {
  const { total, ready } = clipProgress(data.logs)
  const logs = (data.logs || []).join(' ')
  let stage = 'Preparing recording'
  if (data.status === 'queued') stage = data.queue?.position ? 'Queue position ' + data.queue.position : 'Waiting in queue'
  else if (total || /rendering|extracting clip/i.test(logs)) stage = 'Rendering clips'
  else if (/Checking English captions/.test(logs)) stage = 'Checking English captions'
  else if (/Reviewing gameplay/.test(logs)) stage = 'Reviewing frames and on-screen text'
  else if (/Scanning game motion/.test(logs)) stage = 'Finding action and audio peaks'
  else if (/ollama|selecting|scoring|analyzing transcript/i.test(logs)) stage = 'Selecting moments'
  else if (/whisper|transcrib/i.test(logs)) stage = 'Transcribing audio'
  return (
    <div role="status" className="card p-7">
      <div className="flex gap-3 items-center font-medium"><Loader2 className="text-brass motion-safe:animate-spin" size={18}/>{data.stage || stage}</div>
      {total > 0 && <p className="mt-3 text-sm">{ready} of {total} clips ready</p>}
      <p className="text-sm mt-4 text-muted">You can close this tab and reopen the project while the local server runs.</p>
    </div>
  )
}

function Project({ project, data, onRefresh }) {
  const jobId = project.job_id
  const result = data.result
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')

  async function changeProject(remove) {
    if (pending) return
    if (remove && !window.confirm('Delete “' + project.project_name + '” and its source video, permission record and generated clips? This cannot be undone.')) return
    setPending(true)
    setError('')
    try {
      const endpoint = projectsUrl + '/' + jobId
      const response = await apiJson(remove ? endpoint : endpoint + '/retry', { method: remove ? 'DELETE' : 'POST' })
      if (remove) location.hash = ''
      else if (response.job_id !== jobId) location.hash = response.job_id
      else onRefresh()
    } catch (e) {
      setError(e.detail || 'Project could not be updated. Check the local server and try again.')
    } finally {
      setPending(false)
    }
  }
  return (
    <section className="space-y-6 [overflow-wrap:anywhere]">
      <a className="inline-flex items-center gap-2 text-sm hover:text-brass" href="#"><ArrowLeft size={16}/>All projects</a>
      <div className="flex items-center gap-4 flex-wrap">
        <h1 className="font-display text-2xl text-ink">{project.project_name}</h1>
        <JobState status={data.status}/>
      </div>
      <div className="flex gap-x-6 gap-y-2 flex-wrap text-sm text-muted">
        <span>Created {date(project.created_at)}</span>
        {project.started_at && <span>Started {date(project.started_at)}</span>}
        {project.completed_at && <span>Completed {date(project.completed_at)}</span>}
      </div>
      <details className="text-sm border-y border-rule py-4">
        <summary className="cursor-pointer hover:text-brass">Source and permissions</summary>
        <dl className="mt-4 grid sm:grid-cols-[auto_1fr] gap-x-5 gap-y-2">
          {Object.entries({
            'Rights basis': rights[project.rights_basis], 'Confirmed': project.acknowledged && date(project.created_at),
            Creator: project.creator, Description: project.description, [project.download_allowed ? 'YouTube import' : 'YouTube reference']: project.reference_url,
            Profile: profiles[project.profile || 'podcast']?.[0],
            Game: project.game === 'league' ? 'League of Legends' : null,
            Layout: ['gaming', 'esports'].includes(project.profile) ? layouts[project.game_layout] : null,
            'Names and terms': project.vocabulary, Notes: project.notes, Instructions: project.instructions,
          }).filter(([, value]) => value).map(([label, value]) => (
            <div className="contents" key={label}><dt className="text-muted">{label}</dt><dd>{value}</dd></div>
          ))}
        </dl>
      </details>
      {data.status === 'failed' && <div className="card p-6 space-y-4">
        <p role="alert" className="text-danger">{project.error || data.error || 'Processing failed. Check your local Whisper and Ollama setup before retrying.'}</p>
        <button disabled={pending} className="btn-primary" onClick={() => changeProject(false)}><RefreshCw size={16}/>Retry</button>
      </div>}
      {active(data.status) && <Processing data={data}/>}
      {data.status === 'completed' && (result?.clips?.length
        ? <ClipReview key={jobId} project={project} clips={result.clips} onRefresh={onRefresh}/>
        : <p>No clips in this project.</p>)}
      {!active(data.status) && <div className="border-t border-rule pt-5">
        <button disabled={pending} className="btn-danger text-danger" onClick={() => changeProject(true)}>
          <Trash2 size={16}/>Delete project
        </button>
        {error && <p role="alert" className="text-danger mt-3">{error}</p>}
      </div>}
    </section>
  )
}

export default function ClipForge() {
  const [jobId, setJobId] = useState(() => location.hash.slice(1))
  const [projects, setProjects] = useState(null)
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const refresh = () => setRevision(n => n + 1)
  useEffect(() => {
    function navigate() {
      setData(null)
      setError('')
      setJobId(location.hash.slice(1))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', navigate)
    return () => window.removeEventListener('hashchange', navigate)
  }, [])

  useEffect(() => {
    let disposed = false
    let timer
    async function read() {
      try {
        const list = await apiJson(projectsUrl)
        const current = list.find(item => item.job_id === jobId)
        // An interrupted job may have only its persisted project after restart.
        const status = current && (current.status === 'failed'
          ? current
          : await apiJson('/api/status/' + jobId))
        if (disposed) return
        setProjects(list)
        setData(status)
        setError(jobId && !current ? 'Project not found. Return to ClipForge to open another recording.' : '')
        if (jobId ? status && active(status.status) : list.some(item => active(item.status))) {
          timer = setTimeout(read, jobId ? 2000 : 5000)
        }
      } catch (e) {
        if (!disposed) setError(e.detail || 'Could not load projects. Check your local server.')
      }
    }
    read()
    return () => { disposed = true; clearTimeout(timer) }
  }, [jobId, revision])

  const project = projects?.find(item => item.job_id === jobId)

  return (
    <>
      <header className="border-b border-rule">
        <div className="max-w-6xl mx-auto px-4 h-16 flex items-center justify-between">
          <a className="inline-flex items-center gap-2.5 text-xl tracking-tight font-semibold text-ink" href="#"><img width="30" height="30" alt="" src="/clipforge.svg"/>ClipForge</a>
          <div className="flex items-center gap-6">
            {!jobId && <button className="flex gap-2 items-center text-sm hover:text-brass py-3"
              onClick={() => document.getElementById('projects').focus()}>
              <FolderOpen size={16}/>Projects
            </button>}
            <span className="inline-flex items-center gap-2 text-sm text-muted">
              <Monitor aria-label="Local workspace" size={16}/><span className="hidden sm:inline">Local workspace</span>
            </span>
          </div>
        </div>
      </header>
      <main className="max-w-6xl mx-auto px-4 py-8 sm:py-10 space-y-10">
        {error && <div role="alert" className="flex items-center gap-4 flex-wrap text-danger">
          {error}<button onClick={refresh} className="btn-ghost"><RefreshCw size={16}/>Refresh</button>
        </div>}
        {jobId ? (data && project
          ? <Project key={jobId} project={project} data={data} onRefresh={refresh}/>
          : !error && <p role="status">Opening project…</p>)
          : <>
            <NewProject projects={projects} onCreated={id => { location.hash = id }}/>
            <ProjectHistory projects={projects}/>
          </>}
      </main>
    </>
  )
}
