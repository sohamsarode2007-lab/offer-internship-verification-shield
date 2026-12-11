import { useEffect, useId } from 'react'
import styles from './App.module.css'
import { MORE_LETTERS, NUMBERED_LETTERS } from './demoLetters'

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false
  return target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)
}

/** One-click demo letters. Keys 1-8 run the numbered letters when focus is not in a text field. */
export function DemoPicker({ onPick, disabled }: { onPick: (stem: string) => void; disabled: boolean }) {
  const titleId = useId()
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (disabled || event.repeat || event.altKey || event.ctrlKey || event.metaKey) return
      if (isTypingTarget(event.target) || document.querySelector('[aria-modal="true"]')) return
      const n = Number(event.key)
      if (!Number.isInteger(n) || n < 1 || n > NUMBERED_LETTERS.length) return
      event.preventDefault()
      onPick(NUMBERED_LETTERS[n - 1].stem)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [disabled, onPick])
  return <section className={styles.demoPicker} aria-labelledby={titleId}>
    <h2 id={titleId}>Demo letters (fictional)</h2>
    <div className={styles.demoButtons}>
      {NUMBERED_LETTERS.map((letter, i) => <button key={letter.stem} type="button" className={styles.secondaryButton}
        disabled={disabled} aria-keyshortcuts={String(i + 1)} onClick={() => onPick(letter.stem)}>
        <span className={styles.demoKey} aria-hidden="true">{i + 1}</span>{letter.label}</button>)}
    </div>
    <div className={`${styles.demoButtons} ${styles.demoMore}`}>
      <span className={styles.demoMoreLabel}>More</span>
      {MORE_LETTERS.map(letter => <button key={letter.stem} type="button" className={styles.secondaryButton}
        disabled={disabled} onClick={() => onPick(letter.stem)}>{letter.label}</button>)}
    </div>
    <p className={styles.help}>All companies in these letters are fictional.</p>
  </section>
}
