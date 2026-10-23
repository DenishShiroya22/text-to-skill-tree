import { SourceEditor } from './components/SourceEditor'
import { QuizPanel } from './components/QuizPanel'
import { Icon } from './components/Icon'
import { useQuizStore } from './store/quizStore'
import { LessonPanel } from './components/LessonPanel'

export default function App() {
  const { error, clearError, learningMode, setLearningMode, lessonError, clearLessonError, lessonView } = useQuizStore()
  const displayedError = lessonError || error
  return <div className="app-shell">
    <a className="skip-link" href="#workspace">Skip to learning workspace</a>
    <header className="site-header">
      <a className="brand" href="/" aria-label="Text to Skill Tree home"><span className="brand-mark"><Icon name="branch" /></span><span>Text to <strong>Skill Tree</strong></span></a>
      <span className="header-label"><span className="small-dot" /> THE LEARNING LAB</span>
    </header>
    <main>
      <section className="hero" aria-labelledby="hero-title">
        <div className="hero-copy"><span className="hero-badge"><Icon name="spark" /> SMALL CHALLENGES. DEEPER UNDERSTANDING.</span>
          <h1 id="hero-title">Transform What You Read<br className="desktop-break" /> Into <span>What You Know</span><span className="accent-period">.</span></h1>
          <p>Paste educational content and test your understanding<br className="desktop-break" /> with an AI-generated challenge.</p>
        </div>
        <div className="hero-note"><span className="note-line" /><Icon name="book" /><p>Don’t just collect knowledge.<br /><span>Make it yours.</span></p></div>
      </section>
      <div className="journey" aria-label="How it works"><span><b>01</b> Bring your curiosity</span><span className="journey-line" /><span><b>02</b> Challenge your understanding</span><span className="journey-line" /><span><b>03</b> Learn from the answer</span></div>
      <div className="learning-modes" role="group" aria-label="Choose your learning mode">
        <button type="button" aria-pressed={learningMode === 'quiz'} onClick={() => setLearningMode('quiz')}><Icon name="spark" />Quiz practice<span>5–20 questions</span></button>
        <button type="button" aria-pressed={learningMode === 'lesson'} onClick={() => setLearningMode('lesson')}><Icon name="book" />Learn with a tutor<span>Personalized lesson + quiz</span></button>
      </div>
      {displayedError && <div className="error-banner" role="alert"><div><strong>Let’s try that again.</strong><p>{displayedError}</p></div><button type="button" onClick={lessonError ? clearLessonError : clearError} aria-label="Dismiss error">×</button></div>}
      <div id="workspace" className="workspace"><SourceEditor />{learningMode === 'lesson' && lessonView === 'lesson' ? <LessonPanel /> : <QuizPanel />}</div>
      <section className="learning-note"><span className="note-icon"><Icon name="branch" /></span><div><h2>Understanding grows with practice.</h2><p>One focused question helps you move from recognizing an idea to remembering it.</p></div><span className="note-label">READ. RECALL. REPEAT.</span></section>
    </main>
    <footer><span>Text to Skill Tree <span className="footer-divider">/</span> Plant an idea. Grow your understanding.</span><span>AI-generated questions · Verify with your source</span></footer>
  </div>
}
