import { useEffect, useRef, useState } from 'react'

type Theme = 'light' | 'dark'
const storageKey = 'rivalbite.theme'
const systemQuery = '(prefers-color-scheme: dark)'

function savedTheme(): Theme | null {
  try {
    const value = localStorage.getItem(storageKey)
    return value === 'dark' || value === 'light' ? value : null
  } catch {
    return null
  }
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(() => document.documentElement.dataset.theme === 'dark' ? 'dark' : 'light')
  const preference = useRef(savedTheme())

  function applyTheme(next: Theme) {
    document.documentElement.dataset.theme = next
    setTheme(next)
  }

  useEffect(() => {
    const query = matchMedia(systemQuery)
    const update = () => applyTheme(preference.current ?? (query.matches ? 'dark' : 'light'))
    const changed = (event: StorageEvent) => {
      if (event.key !== storageKey && event.key !== null) return
      preference.current = savedTheme()
      update()
    }
    update()
    query.addEventListener('change', update)
    window.addEventListener('storage', changed)
    return () => {
      query.removeEventListener('change', update)
      window.removeEventListener('storage', changed)
    }
  }, [])

  function toggle() {
    const next = theme === 'dark' ? 'light' : 'dark'
    preference.current = next
    try { localStorage.setItem(storageKey, next) } catch {}
    applyTheme(next)
  }

  const label = theme === 'dark' ? 'Switch to light mode' : 'Switch to dark mode'
  return <button className="theme-toggle secondary" type="button" onClick={toggle} aria-label={label} title={label}>
    <svg className="theme-icon theme-icon--sun" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" aria-hidden="true">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M5 19l1.5-1.5m11-11L19 5" />
    </svg>
    <svg className="theme-icon theme-icon--moon" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M19.8 15A8 8 0 0 1 9 4.2 8.5 8.5 0 1 0 19.8 15Z" />
    </svg>
  </button>
}
