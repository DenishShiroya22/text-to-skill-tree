import { useState } from 'react'
import { characterCount, MAX_QUESTION_COUNT, MIN_QUESTION_COUNT, MAX_TEXT_LENGTH, useQuizStore, validateText } from '../store/quizStore'
import { Icon } from './Icon'
import { PersonaSelector } from './PersonaSelector'

const EXAMPLE = `## How plants turn sunlight into energy\n\nPhotosynthesis is the process by which plants convert light energy into chemical energy. Chlorophyll, a green pigment in chloroplasts, absorbs sunlight. Plants use this energy to combine carbon dioxide and water into glucose, releasing oxygen as a byproduct. Glucose provides the energy and building material a plant needs to grow.`

export function SourceEditor() {
  const { text, quiz, status, questionCount, setQuestionCount, setText, generateQuiz, resetQuiz,
    learningMode, currentLesson, lessonStatus, generateLesson, returnToInput } = useQuizStore()
  const [touched, setTouched] = useState(false)
  const lessonMode = learningMode === 'lesson'
  const generating = lessonMode ? lessonStatus === 'generating' : status === 'generating'
  const locked = lessonMode ? !!currentLesson : !!quiz || generating || status === 'submitting'
  const validation = touched ? validateText(text) : null
  return <section className="panel source-panel" aria-labelledby="source-title">
    <div className="panel-heading">
      <div className="flex items-center gap-3"><span className="step-number">01</span><h2 id="source-title">Your source material</h2></div>
      <span className="tiny-tag">TEXT / MARKDOWN</span>
    </div>
    <div className="editor-body">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-5">
        <label htmlFor="source" className="field-label">What are you learning today?</label>
        {!locked && <button className="text-button" type="button" onClick={() => { setText(EXAMPLE); setTouched(false) }}>Try an example <span aria-hidden="true">↗</span></button>}
        {(quiz || currentLesson) && <button className="text-button" type="button" disabled={!lessonMode && status === 'submitting'} onClick={lessonMode ? returnToInput : resetQuiz}>Edit source <span aria-hidden="true">↗</span></button>}
      </div>
      <textarea id="source" value={text} disabled={locked} onChange={(event) => setText(event.target.value)} onBlur={() => setTouched(true)}
        placeholder={'Paste a passage, lecture notes, or a concept you want to understand…\n\nFor example: Gradient descent is an optimization algorithm that minimizes a loss function by iteratively adjusting parameters in the direction of the negative gradient.'}
        aria-describedby="source-hint source-count source-validation" aria-invalid={!!validation} spellCheck="false" />
      <div className="editor-meta"><span id="source-hint">20–12,000 characters · Plain text or Markdown</span><span id="source-count" className={characterCount(text.trim()) > MAX_TEXT_LENGTH ? 'text-rose-300' : ''}>{characterCount(text).toLocaleString()} / 12,000</span></div>
      <p id="source-validation" className="validation">{validation && !locked ? validation : '\u00a0'}</p>
      {lessonMode ? <PersonaSelector /> : <div className="question-count-control">
        <div><label htmlFor="question-count" className="field-label">Number of questions</label><p id="question-count-hint">Choose 5–20 questions for your quiz.</p></div>
        <select id="question-count" value={questionCount} disabled={locked} aria-describedby="question-count-hint" onChange={(event) => setQuestionCount(Number(event.target.value))}>
          {Array.from({ length: MAX_QUESTION_COUNT - MIN_QUESTION_COUNT + 1 }, (_, index) => MIN_QUESTION_COUNT + index).map((count) => <option key={count} value={count}>{count} questions</option>)}
        </select>
      </div>}
      <button className="primary-button w-full" type="button" disabled={locked || generating || !!validateText(text)} onClick={() => void (lessonMode ? generateLesson() : generateQuiz())}>
        {generating ? <><span className="spinner" /> {lessonMode ? 'Preparing your lesson…' : 'Creating your challenge…'}</> : <><Icon name="spark" /> {lessonMode ? 'Start Learning' : 'Generate Quiz'} <Icon name="arrow" /></>}
      </button>
      <p className="privacy-note">Your content is sent to Groq to create your {lessonMode ? 'lesson' : 'questions'}.</p>
    </div>
    <div className="source-footnote"><span className="small-dot" /> A little reading. A moment of recall. Lasting understanding.</div>
  </section>
}
