/** Mesma política do backend (core/passwords.py), para avisar antes de enviar. */
export function passwordProblem(pw: string): string | null {
  if (pw.length < 10) return 'A senha precisa ter pelo menos 10 caracteres.'
  if (/^\d+$/.test(pw) || /^[a-zA-ZÀ-ÿ]+$/.test(pw)) return 'Use letras e também números ou símbolos.'
  return null
}
