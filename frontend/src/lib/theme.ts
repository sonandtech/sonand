import { useSyncExternalStore } from 'react'

/** Tema escolhido pela pessoa; "system" acompanha o Windows/celular. */
export type ThemeMode = 'light' | 'dark' | 'system'

const KEY = 'sonand-theme'
const media = () => window.matchMedia('(prefers-color-scheme: dark)')
const listeners = new Set<() => void>()

function read(): ThemeMode {
  try {
    const v = localStorage.getItem(KEY)
    if (v === 'light' || v === 'dark') return v
  } catch {
    /* armazenamento bloqueado: segue o sistema */
  }
  return 'system'
}

let mode: ThemeMode = typeof window === 'undefined' ? 'system' : read()

export function resolveTheme(m: ThemeMode, prefersDark: boolean): 'light' | 'dark' {
  return m === 'system' ? (prefersDark ? 'dark' : 'light') : m
}

function apply() {
  const dark = resolveTheme(mode, media().matches) === 'dark'
  document.documentElement.classList.toggle('dark', dark)
  listeners.forEach((l) => l())
}

export function setThemeMode(next: ThemeMode) {
  mode = next
  try {
    if (next === 'system') localStorage.removeItem(KEY)
    else localStorage.setItem(KEY, next)
  } catch {
    /* sem armazenamento: vale só nesta aba */
  }
  apply()
}

/** Liga a troca automática quando o sistema muda e ativa a transição suave. */
export function initTheme() {
  apply()
  media().addEventListener('change', apply)
  requestAnimationFrame(() => document.documentElement.classList.add('theme-ready'))
}

function subscribe(cb: () => void) {
  listeners.add(cb)
  return () => listeners.delete(cb)
}

export function useTheme() {
  const current = useSyncExternalStore(subscribe, () => mode)
  const isDark = useSyncExternalStore(subscribe, () => document.documentElement.classList.contains('dark'))
  return {
    mode: current,
    isDark,
    setMode: setThemeMode,
    toggle: () => setThemeMode(isDark ? 'light' : 'dark'),
  }
}
