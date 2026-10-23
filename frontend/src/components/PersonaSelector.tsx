import { PERSONAS } from '../types/lesson'
import { useQuizStore } from '../store/quizStore'

export function PersonaSelector() {
  const { selectedPersona, setSelectedPersona } = useQuizStore()
  return <fieldset className="persona-selector">
    <legend>Choose your teaching style</legend>
    <div className="persona-options">{PERSONAS.map((persona) => <label key={persona.id} className={`persona-card ${selectedPersona === persona.id ? 'selected' : ''}`}>
      <input type="radio" name="persona" checked={selectedPersona === persona.id} onChange={() => setSelectedPersona(persona.id)} />
      <span className="persona-tag">{persona.tag}</span>
      <strong>{persona.name}</strong>
      <span className="persona-description">{persona.description}</span>
    </label>)}</div>
  </fieldset>
}
