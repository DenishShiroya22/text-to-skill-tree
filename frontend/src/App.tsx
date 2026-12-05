import { SourceEditor } from './components/SourceEditor'
import { QuizPanel } from './components/QuizPanel'
import { Icon } from './components/Icon'
import { useQuizStore } from './store/quizStore'
import { LessonPanel } from './components/LessonPanel'

export default function App() {
  const { error, clearError, lessonError, clearLessonError, lessonView } = useQuizStore()
  const displayedError = lessonError || error
  return <div className="app-shell">
    <a className="skip-link" href="#workspace">Skip to learning workspace</a>
    <header className="site-header">
      <a className="brand" href="/" aria-label="Text to Skill Tree home"><span className="brand-mark"><Icon name="branch" /></span><span>Text to <strong>Skill Tree</strong></span></a>
    </header>
    <main>
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero-copy">
          <h1 id="hero-title">Learn from <span>your notes.</span></h1>
          <p>Get a lesson, then test yourself.</p>
        </div>
      </section>
      {displayedError && <div className="error-banner" role="alert"><p>{displayedError}</p><button type="button" onClick={lessonError ? clearLessonError : clearError} aria-label="Dismiss error">×</button></div>}
      <div id="workspace" className="workspace"><SourceEditor />{lessonView === 'lesson' ? <LessonPanel /> : <QuizPanel />}</div>
    </main>
    <footer><span>Text to Skill Tree</span></footer>
  </div>
}
