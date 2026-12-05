import { useQuizStore } from '../store/quizStore'

export function AssessmentResults() {
  const { summary, summaryStatus, summaryError, status, loadSummary, practiceWeakConcepts } = useQuizStore()
  if (summaryStatus === 'loading') return <p className="assessment-loading" role="status">Loading your review…</p>
  if (summaryError) return <div className="assessment-review" role="alert"><p>{summaryError}</p>
    <button className="text-button" type="button" onClick={() => void loadSummary()}>Retry review</button></div>
  if (!summary) return null
  return <section className="assessment-review" aria-labelledby="review-title">
    <h4 id="review-title">Your review</h4>
    <p>{summary.correct} correct · {summary.incorrect} incorrect · {summary.percentage}%</p>
    <ul className="concept-results">{summary.by_concept.map((item) => <li key={item.name}>
      <div><strong>{item.name}</strong><span>{item.correct} / {item.total}</span></div>
      <p>{item.evidence}</p>
    </li>)}</ul>
    <p className="assessment-caution">This quiz is a snapshot of your understanding, not proof of mastery.</p>
    {summary.suggested_topics.length > 0 && <>
      <h5>Topics to revisit</h5>
      <p>{summary.suggested_topics.join(', ')}</p>
      {summary.review_notes?.map((note) => <p key={note}>{note}</p>)}
      {summary.misconceptions.length > 0 && <h5>Possible misunderstandings</h5>}
      {summary.misconceptions.length > 0 && <ul className="misconception-list">{summary.misconceptions.map((item) => <li key={item}>{item}</li>)}</ul>}
      <button className="secondary-button w-full" type="button" disabled={status === 'generating' || status === 'submitting'} onClick={() => void practiceWeakConcepts()}>Practice weak concepts</button>
      <p className="assessment-caution">Five new questions with your current tutor and difficulty.</p>
    </>}
    <details><summary>Performance by task</summary>
      <ul>{summary.by_cognitive_level.map((item) => <li key={item.name}>{item.name}: {item.correct} / {item.total}</li>)}</ul>
      <ul>{summary.by_category.map((item) => <li key={item.name}>{item.name.replaceAll('_', ' ')}: {item.correct} / {item.total}</li>)}</ul>
    </details>
  </section>
}
