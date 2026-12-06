import { useEffect, useRef, useState } from 'react'
import { useQuizStore } from '../store/quizStore'
import { Icon } from './Icon'
import { AssessmentResults } from './AssessmentResults'

function QuotaWait({ until }: { until: number }) {
  const [seconds, setSeconds] = useState(() => Math.max(0, Math.ceil((until - Date.now()) / 1000)))
  useEffect(() => {
    const timer = setInterval(() => setSeconds(Math.max(0, Math.ceil((until - Date.now()) / 1000))), 1000)
    return () => clearInterval(timer)
  }, [until])
  return <p>The AI service is busy. Continuing automatically in {seconds} seconds…</p>
}

export function QuizPanel() {
  const { quiz, result, status, selectedOptionId, questions, results, currentQuestionIndex, nextQuestion, previousQuestion, selectOption, submitAnswer, generateLessonQuiz,
    returnToLesson, quizRetryAt } = useQuizStore()
  const heading = useRef<HTMLHeadingElement>(null)
  const generating = status === 'generating'
  const submitting = status === 'submitting'
  const answeredCount = Object.keys(results).length
  const correctCount = Object.values(results).filter((answer) => answer.is_correct).length
  const complete = questions.length > 0 && answeredCount === questions.length
  const lastQuestion = currentQuestionIndex === questions.length - 1
  useEffect(() => { if (quiz) heading.current?.focus() }, [quiz])

  return <section className={`panel challenge-panel ${quiz ? 'has-quiz' : ''}`} aria-labelledby="challenge-title" aria-busy={generating || submitting}>
    <div className="panel-heading">
      <h2 id="challenge-title">Quiz</h2>
      <span className={`status-tag ${quiz ? 'active' : ''}`}><span className="small-dot" />{complete ? 'COMPLETE' : quiz ? 'IN PROGRESS' : generating ? 'GENERATING' : 'AWAITING CONTENT'}</span>
    </div>
    {!quiz || generating ? <div className="empty-challenge" role="status">
      <div className={`orbit ${generating ? 'is-generating' : ''}`}><div className="orbit-inner"><Icon name="spark" /></div><span className="orbit-dot" /><span className="orbit-dot second" /></div>
      <h3>{generating ? (quizRetryAt ? 'Waiting to continue…' : 'Preparing quiz…') : 'Couldn’t load the quiz.'}</h3>
      {generating && quizRetryAt ? <QuotaWait key={quizRetryAt} until={quizRetryAt} /> : <p>{generating ? 'Planning questions and checking their answers and explanations. This may take a moment.' : 'Try again to continue preparing your quiz.'}</p>}
      {!generating && <button className="secondary-button" type="button" onClick={() => void generateLessonQuiz(true)}>Try quiz again</button>}
    </div> : <div className="quiz-body">
      <div className="quiz-progress-meta"><span className="eyebrow">QUESTION {currentQuestionIndex + 1} OF {questions.length}{quiz.difficulty && <> · {quiz.difficulty.toUpperCase()}</>}</span><span>{answeredCount} answered · {correctCount} correct</span></div>
      <progress className="quiz-progress" value={answeredCount} max={questions.length} aria-label="Questions answered" />
      <h3 ref={heading} tabIndex={-1} className="question">{quiz.question}</h3>
      <form onSubmit={(event) => { event.preventDefault(); void submitAnswer() }}>
        <fieldset disabled={submitting || !!result}>
          <legend className="sr-only">Answer options</legend>
          <div className="options">{quiz.options.map((option, index) => {
            const selected = selectedOptionId === option.id
            const correct = result?.correct_option_id === option.id
            const wrong = !!result && selected && !correct
            return <label key={option.id} className={`option ${selected ? 'selected' : ''} ${correct ? 'right' : ''} ${wrong ? 'wrong' : ''}`}>
              <input type="radio" name="answer" value={option.id} checked={selected} onChange={() => selectOption(option.id)} />
              <span className="option-letter" aria-hidden="true">{correct ? <Icon name="check" /> : String.fromCharCode(65 + index)}</span>
              <span className="option-text">{option.text}{correct && <span className="answer-caption">Correct answer</span>}{wrong && <span className="answer-caption">Your answer</span>}</span>
              <span className="radio-marker" aria-hidden="true" />
            </label>
          })}</div>
        </fieldset>
        {result ? <div className={`result ${result.is_correct ? 'success' : 'retry'}`} role="status">
          <div className="result-icon"><Icon name={result.is_correct ? 'check' : 'book'} /></div>
          <div className="quiz-feedback">
            <h4>{result.is_correct ? 'Correct.' : 'Not quite.'}</h4>
            {result.concept && <p className="feedback-concept">{result.concept}</p>}
            {!result.is_correct && result.selected_answer && <p>You selected: {result.selected_answer}</p>}
            {!result.is_correct && <p>{result.selected_option_rationale || 'The correct answer is highlighted above.'}</p>}
            {!result.is_correct && result.correct_answer && <p><strong>Correct answer:</strong> {result.correct_answer}</p>}
            {result.explanation && <p>{result.explanation}</p>}
            {result.takeaway && <p><strong>Takeaway:</strong> {result.takeaway}</p>}
          </div>
        </div> : <button className="primary-button w-full submit-button" disabled={!selectedOptionId || submitting} type="submit">{submitting ? <><span className="spinner" /> Checking your answer…</> : <>Submit Answer <Icon name="arrow" /></>}</button>}
      </form>
      {complete && <div className="quiz-summary" role="status"><h4>Quiz complete</h4><p>You got <strong>{correctCount} of {questions.length}</strong> questions correct.</p></div>}
      {complete && <AssessmentResults />}
      <div className="quiz-navigation">
        {currentQuestionIndex > 0 && <button type="button" className="secondary-button" disabled={submitting} onClick={previousQuestion}>Previous Question</button>}
        {result && !lastQuestion && <button type="button" className="primary-button" onClick={nextQuestion}>Next Question <Icon name="arrow" /></button>}
      </div>
      {complete && <button type="button" className="primary-button w-full mt-5" onClick={() => void generateLessonQuiz(true)}><Icon name="refresh" /> Generate Another Quiz</button>}
    </div>}
    <button className="secondary-button back-to-lesson" type="button" onClick={returnToLesson}>Return to Lesson</button>
  </section>
}
