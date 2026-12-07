import { useEffect, useRef } from 'react'
import { MAX_QUESTION_COUNT, MIN_QUESTION_COUNT, useQuizStore } from '../store/quizStore'
import { PERSONAS } from '../types/lesson'
import { DIFFICULTIES } from '../types/quiz'
import { Icon } from './Icon'
import { lessonExplanation } from '../services/lessonText'

export function LessonPanel() {
  const { currentLesson, lessonStatus, selectedPersona, status, questionCount, setQuestionCount,
    difficulty, setDifficulty, generateLessonQuiz, generateLesson } = useQuizStore()
  const title = useRef<HTMLHeadingElement>(null)
  const loading = lessonStatus === 'generating'
  const quizBusy = status === 'generating' || status === 'submitting'
  const persona = PERSONAS.find((item) => item.id === (currentLesson?.persona || selectedPersona))!
  useEffect(() => { if (currentLesson) title.current?.focus() }, [currentLesson])
  return <section className="panel lesson-panel" aria-labelledby="lesson-title" aria-busy={loading}>
    <div className="panel-heading"><h2 id="lesson-title">Lesson</h2><Icon name="book" /></div>
    {!currentLesson ? <div className="empty-challenge" role="status">
      <div className={`orbit ${loading ? 'is-generating' : ''}`}><div className="orbit-inner"><Icon name="book" /></div></div>
      <h3>{loading ? 'Preparing your lesson…' : 'Your lesson will appear here.'}</h3>
      {!loading && <p>Add your notes and choose a tutor to begin.</p>}
      {loading && <div className="lesson-skeleton" aria-hidden="true"><span /><span /><span /></div>}
    </div> : <article className="lesson-body">
      <span className="lesson-persona">{persona.name}</span>
      <h3 ref={title} tabIndex={-1} className="lesson-topic">{currentLesson.title}</h3>
      <div className="lesson-explanation">{lessonExplanation(currentLesson.explanation)}</div>
      <section className="lesson-takeaways"><h4>Key takeaways</h4><ul>{currentLesson.key_points.map((point, index) => <li key={index}>{point}</li>)}</ul></section>
      <section className="lesson-example"><h4>Example</h4><p>{currentLesson.example}</p></section>
      <div className="question-count-control">
        <label htmlFor="question-count" className="field-label">Number of questions</label>
        <select id="question-count" value={questionCount} disabled={quizBusy} onChange={(event) => setQuestionCount(Number(event.target.value))}>
          {Array.from({ length: MAX_QUESTION_COUNT - MIN_QUESTION_COUNT + 1 }, (_, index) => MIN_QUESTION_COUNT + index).map((count) => <option key={count} value={count}>{count}</option>)}
        </select>
      </div>
      <div className="question-count-control">
        <label htmlFor="difficulty" className="field-label">Difficulty</label>
        <select id="difficulty" value={difficulty} disabled={quizBusy} onChange={(event) => {
          const choice = DIFFICULTIES.find((item) => item === event.target.value)
          if (choice) setDifficulty(choice)
        }}>
          {DIFFICULTIES.map((item) => <option key={item} value={item}>{item[0].toUpperCase() + item.slice(1)}</option>)}
        </select>
      </div>
      <button type="button" className="primary-button w-full" disabled={quizBusy} onClick={() => void generateLessonQuiz()}>{quizBusy ? 'Preparing quiz…' : 'Take Quiz'} <Icon name="arrow" /></button>
      <div className="lesson-actions"><button className="text-button" type="button" disabled={quizBusy} onClick={() => void generateLesson()}>Regenerate lesson</button></div>
    </article>}
  </section>
}
