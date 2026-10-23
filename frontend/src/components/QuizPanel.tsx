import { useEffect, useRef } from 'react'
import { useQuizStore } from '../store/quizStore'
import { Icon } from './Icon'

export function QuizPanel() {
  const { quiz, result, status, selectedOptionId, selectOption, submitAnswer, generateQuiz, resetQuiz } = useQuizStore()
  const heading = useRef<HTMLHeadingElement>(null)
  const generating = status === 'generating'
  const submitting = status === 'submitting'
  useEffect(() => { if (quiz) heading.current?.focus() }, [quiz])

  return <section className={`panel challenge-panel ${quiz ? 'has-quiz' : ''}`} aria-labelledby="challenge-title" aria-busy={generating || submitting}>
    <div className="panel-heading">
      <div className="flex items-center gap-3"><span className="step-number">02</span><h2 id="challenge-title">Your challenge</h2></div>
      <span className={`status-tag ${quiz ? 'active' : ''}`}><span className="small-dot" />{result ? 'COMPLETE' : quiz ? 'READY' : generating ? 'GENERATING' : 'AWAITING CONTENT'}</span>
    </div>
    {!quiz ? <div className="empty-challenge" role="status">
      <div className={`orbit ${generating ? 'is-generating' : ''}`}><div className="orbit-inner"><Icon name="spark" /></div><span className="orbit-dot" /><span className="orbit-dot second" /></div>
      <span className="eyebrow">{generating ? 'CONNECTING THE DOTS' : 'FROM READING TO RECALL'}</span>
      <h3>{generating ? 'A good question is taking shape.' : 'Let’s see what sticks.'}</h3>
      <p>{generating ? 'Finding a key idea in your text and turning it into a focused challenge.' : 'Add your learning material and we’ll turn a key idea into one thoughtful question.'}</p>
      <div className="empty-detail"><span>1 question</span><span>4 possibilities</span><span>One step forward</span></div>
    </div> : <div className="quiz-body">
      <span className="eyebrow">KNOWLEDGE CHECK · 01 / 01</span>
      <h3 ref={heading} tabIndex={-1} className="question">{quiz.question}</h3>
      <p className="question-hint">Choose the answer that best fits your source.</p>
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
      {result && <button type="button" className="primary-button w-full mt-5" onClick={() => void generateQuiz()}><Icon name="refresh" /> Generate Another Quiz</button>}
      {!result && <button className="text-button new-source" type="button" disabled={submitting} onClick={resetQuiz}>Start over with your source</button>}
    </div>}
  </section>
}
