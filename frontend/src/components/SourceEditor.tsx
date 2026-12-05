import { useState } from 'react'
import { characterCount, MAX_TEXT_LENGTH, useQuizStore, validateText } from '../store/quizStore'
import { Icon } from './Icon'
import { PersonaSelector } from './PersonaSelector'

const EXAMPLE = `## How plants turn sunlight into energy\n\nPhotosynthesis is the process by which plants convert light energy into chemical energy. Chlorophyll, a green pigment in chloroplasts, absorbs sunlight. Plants use this energy to combine carbon dioxide and water into glucose, releasing oxygen as a byproduct. Glucose provides the energy and building material a plant needs to grow.`

export function SourceEditor() {
  const { text, setText, currentLesson, lessonStatus, generateLesson, returnToInput } = useQuizStore()
  const [touched, setTouched] = useState(false)
  const generating = lessonStatus === 'generating'
  const locked = !!currentLesson || generating
  const validation = touched ? validateText(text) : null
  return <section className="panel source-panel" aria-labelledby="source-title">
    <div className="panel-heading">
      <h2 id="source-title">Your notes</h2>
    </div>
    <div className="editor-body">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
        <label htmlFor="source" className="field-label">Source text</label>
        {!locked && <button className="text-button" type="button" onClick={() => { setText(EXAMPLE); setTouched(false) }}>Try an example <span aria-hidden="true">↗</span></button>}
        {currentLesson && <button className="text-button" type="button" onClick={returnToInput}>Edit source <span aria-hidden="true">↗</span></button>}
      </div>
      <textarea id="source" value={text} disabled={locked} onChange={(event) => setText(event.target.value)} onBlur={() => setTouched(true)}
        placeholder="Paste your notes or a passage here…"
        aria-describedby="source-hint source-count source-validation" aria-invalid={!!validation} spellCheck="false" />
      <div className="editor-meta"><span id="source-hint">20–12,000 characters</span><span id="source-count" className={characterCount(text.trim()) > MAX_TEXT_LENGTH ? 'text-rose-300' : ''}>{characterCount(text).toLocaleString()} / 12,000</span></div>
      <p id="source-validation" className="validation">{validation && !locked ? validation : '\u00a0'}</p>
      <PersonaSelector />
      <button className="primary-button w-full" type="button" disabled={locked || !!validateText(text)} onClick={() => void generateLesson()}>
        {generating ? <><span className="spinner" /> Preparing your lesson…</> : <>Start Learning <Icon name="arrow" /></>}
      </button>
    </div>
  </section>
}
