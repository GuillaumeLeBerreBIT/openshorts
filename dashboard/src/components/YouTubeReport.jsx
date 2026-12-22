import { useState } from 'react'
import { Check, Copy, Download, Loader2, Youtube } from 'lucide-react'
import { apiJson } from '../lib/api'

const fields = [
  ['title', 'YouTube title', 2, 100],
  ['description', 'Description', 5, 5000],
  ['tags', 'Tags', 3, 500],
]

export default function YouTubeReport({ endpoint, filename }) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [copied, setCopied] = useState('')
  const tags = (draft?.tags || '').split(',').map(t => t.trim().replace(/^#+/, '')).filter(Boolean)
  const tagLength = tags.join(',').length + tags.filter(t => t.includes(' ')).length * 2
  const invalid = draft && (!draft.title.trim() || !draft.description.trim() || tags.length > 30 ||
    tagLength > 500 || /[<>]/.test(draft.title + draft.description + draft.tags))
  const report = draft && ['TITLE', draft.title, '', 'DESCRIPTION', draft.description, '',
    'TAGS', tags.join(', '), ''].join('\n')

  async function load(save = false, fresh = false) {
    setBusy(true)
    setError('')
    setCopied('')
    try {
      const result = await apiJson(endpoint + (fresh ? '?fresh=true' : ''), save ? {
        method: 'PUT', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ...draft, tags }),
      } : { method: 'POST' })
      setDraft({ ...result, tags: result.tags.join(', ') })
    } catch (e) {
      setError(e.detail || 'Could not load or save the report. Check the studio and try again.')
    } finally { setBusy(false) }
  }

  async function copy(key) {
    try {
      await navigator.clipboard.writeText(key === 'tags' ? tags.join(', ') : draft[key])
      setCopied(key)
      setError('')
    } catch { setError('Select the text and press ⌘C to copy it.') }
  }

  return <div className="space-y-3">
    <button className="btn-ghost border border-rule" aria-expanded={open} onClick={() => {
      if (!open && !draft && !busy) load()
      setOpen(!open)
    }}><Youtube size={16}/>YouTube report</button>
    {open && <div className="border border-rule rounded-card p-4 space-y-4 text-sm">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h3 className="font-semibold">Manual upload</h3>
        <span role="status" className="text-muted inline-flex items-center gap-2">
          {busy ? <><Loader2 size={14} className="motion-safe:animate-spin"/>Working locally…</>
            : ({ saved: 'Saved on this Mac', model: 'Local AI draft', basic: 'Basic draft · check wording', edit: 'Unsaved changes' })[draft?.method]}
        </span>
      </div>
      {draft && <>
        {fields.map(([key, label, rows, limit]) => <div key={key}>
          <div className="flex justify-between items-center gap-2 mb-1">
            <label htmlFor={filename + key} className="font-medium">{label}</label>
            <button type="button" aria-label={'Copy ' + key} className="inline-flex items-center gap-1 text-xs text-brass py-1"
              onClick={() => copy(key)}>{copied === key ? <><Check size={14}/>Copied</> : <><Copy size={14}/>Copy</>}</button>
          </div>
          <textarea id={filename + key} value={draft[key]} rows={rows} maxLength={limit} disabled={busy}
            className="input-field block resize-y" onChange={e => {
              const value = key === 'title' ? e.target.value.replace(/[\n\r]/g, ' ') : e.target.value
              setDraft({ ...draft, [key]: value, method: 'edit' })
              setCopied('')
            }}/>
          <p className="mt-1 text-xs text-muted text-right">{key === 'tags' ? 'Separate with commas · ' + tagLength : draft[key].length}/{limit}</p>
        </div>)}
        <p className="text-muted text-xs">Check names, scores, credits and reuse rights before posting. Saving only changes this report.</p>
        {invalid && <p role="alert">Use a title and description without angle brackets, and at most 30 tags within the limit.</p>}
        <div className="flex items-center gap-3 flex-wrap">
          <button className="btn-primary" disabled={busy || invalid} onClick={() => load(true)}>Save report</button>
          {!invalid && <a className="btn-ghost border border-rule" download={filename + '.txt'}
            href={'data:text/plain;charset=utf-8,' + encodeURIComponent(report)}><Download size={15}/>Download TXT</a>}
          <button className="text-muted hover:text-ink underline underline-offset-4" disabled={busy}
            onClick={() => { if (draft.method !== 'edit' || window.confirm('Replace unsaved changes with a new draft?')) load(false, true) }}>New draft</button>
        </div>
      </>}
      {error && <p role="alert" className="text-danger">{error}</p>}
      {!draft && !busy && <button className="btn-ghost" onClick={() => load()}>Try again</button>}
    </div>}
  </div>
}
