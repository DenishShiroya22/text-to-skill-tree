import { useEffect, useRef } from 'react'
import { useQuizStore } from '../store/quizStore'
import { PERSONAS } from '../types/lesson'
import { Icon } from './Icon'

export function LessonPanel() {
  const { currentLesson, lessonStatus, selectedPersona, status, generateLessonQuiz, generateLesson, returnToInput } = useQuizStore()
  const title = useRef<HTMLHeadingElement>(null)
  const loading = lessonStatus === 'generating'
  const quizBusy = status === 'generating' || status === 'submitting'
  const persona = PERSONAS.find((item) => item.id === (currentLesson?.persona || selectedPersona))!
  useEffect(() => { if (currentLesson) title.current?.focus() }, [currentLesson])
  return <section className="panel lesson-panel" aria-labelledby="lesson-title" aria-busy={loading}>
    <div className="panel-heading"><div className="flex items-center gap-3"><span className="step-number">02</span><h2 id="lesson-title">Your personalized lesson</h2></div><Icon name="book" /></div>
    {!currentLesson ? <div className="empty-challenge" role="status">
      <div className={`orbit ${loading ? 'is-generating' : ''}`}><div className="orbit-inner"><Icon name="book" /></div></div>
      <span className="eyebrow">{persona.name}</span>
      <h3>{loading ? 'Your tutor is connecting the ideas.' : 'Find your way into the topic.'}</h3>
      <p>{loading ? 'Building an explanation, key takeaways, and an example from your source.' : 'Choose a teaching style and start learning. Read your lesson, then check your understanding.'}</p>
      {loading && <div className="lesson-skeleton" aria-hidden="true"><span /><span /><span /></div>}
    </div> : <article className="lesson-body">
      <span className="lesson-persona"><Icon name="spark" />{persona.name}</span>
      <h3 ref={title} tabIndex={-1} className="lesson-topic">{currentLesson.title}</h3>
      <div className="lesson-explanation">{currentLesson.explanation}</div>
      <section className="lesson-takeaways"><h4>Key takeaways</h4><ul>{currentLesson.key_points.map((point, index) => <li key={index}>{point}</li>)}</ul></section>
      <section className="lesson-example"><span className="eyebrow">PUT IT INTO PRACTICE</span><h4>A practical example</h4><p>{currentLesson.example}</p></section>
      <button type="button" className="primary-button w-full" disabled={quizBusy} onClick={() => void generateLessonQuiz()}>{quizBusy ? 'Preparing your check…' : 'Take Quiz'} <Icon name="arrow" /></button>
      <p className="lesson-check-note">One question, based on the lesson you just studied.</p>
      <div className="lesson-actions"><button className="text-button" type="button" onClick={() => void generateLesson()}>Regenerate lesson</button><button className="text-button" type="button" onClick={returnToInput}>Try another persona</button></div>
    </article>}
  </section>
}
