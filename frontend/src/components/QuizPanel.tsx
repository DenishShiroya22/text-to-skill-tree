import { useEffect, useRef } from 'react'
import { useQuizStore } from '../store/quizStore'
import { Icon } from './Icon'

export function QuizPanel() {
  const { quiz, result, status, selectedOptionId, questionCount, questions, results, currentQuestionIndex, nextQuestion, previousQuestion, selectOption, submitAnswer, generateQuiz, resetQuiz,
    learningMode, returnToLesson } = useQuizStore()
  const heading = useRef<HTMLHeadingElement>(null)
  const generating = status === 'generating'
  const submitting = status === 'submitting'
  const answeredCount = Object.keys(results).length
  const correctCount = Object.values(results).filter((answer) => answer.is_correct).length
  const complete = questions.length > 0 && answeredCount === questions.length
  const lastQuestion = currentQuestionIndex === questions.length - 1
  const lessonMode = learningMode === 'lesson'
  const displayCount = lessonMode ? 1 : questionCount
  useEffect(() => { if (quiz) heading.current?.focus() }, [quiz])

  return <section className={`panel challenge-panel ${quiz ? 'has-quiz' : ''}`} aria-labelledby="challenge-title" aria-busy={generating || submitting}>
    <div className="panel-heading">
      <div className="flex items-center gap-3"><span className="step-number">02</span><h2 id="challenge-title">Your challenge</h2></div>
      <span className={`status-tag ${quiz ? 'active' : ''}`}><span className="small-dot" />{complete ? 'COMPLETE' : quiz ? 'IN PROGRESS' : generating ? 'GENERATING' : 'AWAITING CONTENT'}</span>
    </div>
    {!quiz ? <div className="empty-challenge" role="status">
      <div className={`orbit ${generating ? 'is-generating' : ''}`}><div className="orbit-inner"><Icon name="spark" /></div><span className="orbit-dot" /><span className="orbit-dot second" /></div>
      <span className="eyebrow">{generating ? 'CONNECTING THE DOTS' : 'FROM READING TO RECALL'}</span>
      <h3>{generating ? (lessonMode ? 'Your question is taking shape.' : 'Your questions are taking shape.') : 'Let’s see what sticks.'}</h3>
      <p>{generating ? `Creating ${displayCount} focused ${displayCount === 1 ? 'question from your lesson' : 'questions from your text'}.` : lessonMode ? 'Return to your lesson to retry the knowledge check.' : 'Add your learning material and choose how many questions you want to practice.'}</p>
      <div className="empty-detail"><span>{displayCount} {displayCount === 1 ? 'question' : 'questions'}</span><span>4 choices each</span><span>One step forward</span></div>
    </div> : <div className="quiz-body">
      <div className="quiz-progress-meta"><span className="eyebrow">QUESTION {currentQuestionIndex + 1} OF {questions.length}</span><span>{answeredCount} answered · {correctCount} correct</span></div>
      <progress className="quiz-progress" value={answeredCount} max={questions.length} aria-label="Questions answered" />
      <h3 ref={heading} tabIndex={-1} className="question">{quiz.question}</h3>
      <p className="question-hint">Choose the answer that best fits your {lessonMode ? 'lesson' : 'source'}.</p>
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
          <div><h4>{result.is_correct ? 'That’s knowledge taking root.' : 'Every attempt is a step forward.'}</h4><p>{result.message}</p></div>
        </div> : <button className="primary-button w-full submit-button" disabled={!selectedOptionId || submitting} type="submit">{submitting ? <><span className="spinner" /> Checking your answer…</> : <>Submit Answer <Icon name="arrow" /></>}</button>}
      </form>
      {complete && <div className="quiz-summary" role="status"><h4>Quiz complete</h4><p>You got <strong>{correctCount} of {questions.length}</strong> questions correct.</p></div>}
      <div className="quiz-navigation">
        {currentQuestionIndex > 0 && <button type="button" className="secondary-button" disabled={submitting} onClick={previousQuestion}>Previous Question</button>}
        {result && !lastQuestion && <button type="button" className="primary-button" onClick={nextQuestion}>Next Question <Icon name="arrow" /></button>}
      </div>
      {complete && <button type="button" className="primary-button w-full mt-5" onClick={() => void generateQuiz()}><Icon name="refresh" /> Generate Another Quiz</button>}
      {!result && <button className="text-button new-source" type="button" disabled={submitting} onClick={resetQuiz}>Start over with your source</button>}
    </div>}
    {lessonMode && <button className="secondary-button back-to-lesson" type="button" onClick={returnToLesson}>Return to Lesson</button>}
  </section>
}
