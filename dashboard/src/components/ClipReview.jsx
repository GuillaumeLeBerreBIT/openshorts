import { useState } from 'react'
import { Captions, Check, Crosshair, Download, Pencil, Scissors, Trash2, Type } from 'lucide-react'
import ClipEditor from './ClipEditor'
import ReframeEditor from './ReframeEditor'
import SubtitleModal from './SubtitleModal'
import YouTubeReport from './YouTubeReport'
import HookModal from './HookModal'
import { apiJson } from '../lib/api'

function clock(seconds) {
  return Math.floor(seconds / 60) + ':' + String(Math.floor(seconds % 60)).padStart(2, '0')
}

function captionStyle(options) {
  const { captions, remotion: _preview, ...style } = options
  const fields = Object.entries(style).map(([key, value]) => [
    key.replace(/[A-Z]/g, c => '_' + c.toLowerCase()), value,
  ])
  return { ...Object.fromEntries(fields), words: captions || null }
}

function Candidate({ jobId, clip, index, endpoint, selected, toggle, onRefresh }) {
  const [dialog, setDialog] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [media, setMedia] = useState('')
  const [words, setWords] = useState(null)
  const title = clip.video_title_for_youtube_short || 'Clip ' + (index + 1)
  const file = clip.video_url.split('/').pop()
  const pristine = clip.video_url.replace(/[^/]+$/, file.replace(/^(?:(?:subtitled|hooked)_\d+_|hook_)+/, ''))
  const exportUrl = endpoint + '/clips/' + index
  const transcript = '/api/clip/' + jobId + '/' + index + '/transcript'
  const close = () => { if (!busy) setDialog('') }
  const done = () => {
    setWords(null)
    setDialog('')
    onRefresh()
  }
  async function save(url, body, method = 'POST') {
    setError('')
    setBusy(true)
    try {
      await apiJson(url, { method, headers: { 'Content-Type': 'application/json' },
        body: body && JSON.stringify(method === 'POST'
          ? { job_id: jobId, clip_index: index, input_filename: file, ...body }
          : body) })
      done()
    } catch (e) {
      setError(e.detail || 'Could not save this edit. Reload the project and try again.')
      setDialog('')
    } finally { setBusy(false) }
  }
  const editor = { jobId, clipIndex: index, clipTitle: title, onClose: close }
  const overlay = { isOpen: true, isProcessing: busy, videoUrl: pristine, onClose: close }
  const hook = clip.auto_hook
  const score = clip.predicted_score
  return (
    <article className="card p-4 sm:p-6 grid sm:grid-cols-[200px_minmax(0,1fr)] items-start gap-6">
      <video key={file} src={clip.video_url} controls playsInline preload="metadata" aria-label={title}
        className="mx-auto w-full max-w-[240px] aspect-[9/16] rounded-lg bg-black"
        onLoadedMetadata={({ currentTarget: v }) => setMedia(clock(v.duration) + ' · ' + v.videoWidth + ' × ' + v.videoHeight)}
        onError={() => setError('This video could not be played. Check the project files.')}/>
      <div className="space-y-4 min-w-0">
        <div className="flex flex-wrap gap-3 justify-between items-center text-sm text-muted">
          <label className="flex items-center gap-2 text-ink cursor-pointer"><input type="checkbox" checked={selected} onChange={toggle}
            className="accent-brass w-4 h-4"/>Clip {String(index + 1).padStart(2,'0')}</label>
          <span className="readout">{media}{clip.bytes ? ' · ' + (clip.bytes / 1048576).toFixed(1) + ' MB' : ''}</span>
          {Number.isFinite(score) && <span>Model estimate {score}/100</span>}
        </div>
        {dialog === 'title' ? (
          <form className="flex gap-2" onSubmit={e => {
            e.preventDefault()
            save(exportUrl, { title: e.currentTarget.elements.title.value }, 'PATCH')
          }}>
            <input autoFocus aria-label="Clip title" className="input-field flex-1 min-w-0" name="title" defaultValue={title} required maxLength={100}/>
            <button disabled={busy} className="btn-primary"><Check size={16}/>Save</button>
            <button type="button" className="btn-ghost" onClick={close}>Cancel</button>
          </form>
        ) : <button className="text-xl font-semibold text-ink hover:text-brass text-left break-words" onClick={() => setDialog('title')}>
          {title} <Pencil aria-label="Rename clip" className="inline ml-1" size={15}/>
        </button>}
        {clip.why && <p className="text-sm leading-relaxed">Model rationale · {clip.why}</p>}
        <div className="text-sm text-muted flex flex-wrap gap-x-4 gap-y-1">
          <span className="readout">Source {clock(clip.start)} – {clock(clip.end)}</span>
          <button className="underline underline-offset-4 hover:text-ink" onClick={async () => {
            if (words) return setWords(null)
            try {
              const data = await apiJson(transcript)
              setWords(data.captions.map(w => w.text).join(' ') || 'No words in this cut.')
            } catch { setError('Could not load the transcript.') }
          }}>{words ? 'Hide transcript' : 'Read transcript'}</button>
          <a className="hover:text-ink" href={transcript + '?format=srt'}>Save SRT</a>
        </div>
        {words && <p className="leading-relaxed text-sm border-l-2 border-brass pl-3">{words}</p>}
        <div className="flex flex-wrap gap-2">
          {[[Scissors,'Trim','trim'], [Crosshair,'Framing','frame'], [Captions,'Captions','captions'], [Type,'Hook','hook']]
            .map(([Icon, label, action]) => <button key={action} className="btn-ghost border border-rule" disabled={busy}
              onClick={() => setDialog(action)}><Icon size={16}/>{label}</button>)}
        </div>
        <YouTubeReport key={JSON.stringify([file, title, clip.start, clip.end])}
          endpoint={exportUrl + '/youtube'} filename={'YouTube-' + jobId.slice(0, 8) + '-' + String(index + 1).padStart(2, '0')}/>
        <div className="flex items-center flex-wrap gap-3 pt-4 border-t border-rule">
          <a className="btn-primary" href={exportUrl}><Download size={16}/>Download MP4</a>
          <button className="btn-danger" disabled={busy} onClick={() => {
            if (window.confirm('Delete “' + title + '” and its rendered versions? The source and other clips will be kept.')) {
              save(exportUrl, null, 'DELETE')
            }
          }}><Trash2 size={15}/>Delete clip</button>
        </div>
        {error && <p role="alert" className="text-danger">{error}</p>}
      </div>
      {dialog === 'trim' && <ClipEditor {...editor} onRerendered={done}/>}
      {dialog === 'frame' && <ReframeEditor {...editor} onReframed={done}/>}
      {dialog === 'captions' && <SubtitleModal {...overlay} jobId={jobId} clipIndex={index}
        onGenerate={style => save('/api/subtitle', captionStyle(style))}
        onRemove={file.startsWith('subtitled_') ? () => save('/api/subtitle/remove', {}) : null}/>}
      {dialog === 'hook' && <HookModal {...overlay} initialText={hook?.text || clip.viral_hook_text || title}
        durationInSeconds={clip.end - clip.start} hasCaptions={file.startsWith('subtitled_')} serverRender burnedHook={hook?.text}
        onGenerate={({ remotion, ...options }) => save('/api/hook', { ...options, duration_seconds: remotion.displayDurationSec })}
        onRemove={hook ? () => save('/api/hook', { remove: true }) : null}/>}
    </article>
  )
}

export default function ClipReview({ project, clips, onRefresh }) {
  const [selected, setSelected] = useState([])
  const endpoint = '/api/clipforge/projects/' + project.job_id
  const indices = clips.flatMap((clip, i) => clip.video_url && !clip.deleted ? [i] : [])
  const batch = indices.filter(i => selected.includes(i))
  if (!indices.length) return <p>All clips were removed. Your source recording is still saved.</p>
  return (
    <section className="space-y-5">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <h2 className="text-xl font-semibold text-ink">Review clips ({indices.length})</h2>
        <div className="inline-flex items-center gap-3">
          <button className="btn-ghost" onClick={() => setSelected(batch.length === indices.length ? [] : indices)}>
            {batch.length === indices.length ? 'Clear selection' : 'Select all'}
          </button>
          {batch.length > 0 && <a className="btn-primary" href={endpoint + '/export?indices=' + batch.join(',')}>
            <Download size={16}/>Download ZIP ({batch.length})</a>}
        </div>
      </div>
      {indices.map(i => <Candidate key={i} index={i} jobId={project.job_id} endpoint={endpoint} clip={clips[i]}
        selected={batch.includes(i)} onRefresh={onRefresh}
        toggle={() => setSelected(batch.includes(i) ? batch.filter(n => n !== i) : [...batch, i])}/>)}
    </section>
  )
}
