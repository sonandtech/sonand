import { ACCEPTED_FILES, MAX_FILE_BYTES } from './labels'

const ACCEPTED = ACCEPTED_FILES.split(',')

/** Valida tipo e tamanho no cliente; o backend valida de novo pelo conteúdo. */
export function validateFiles(files: File[]): { ok: File[]; errors: string[] } {
  const ok: File[] = []
  const errors: string[] = []
  for (const f of files) {
    if (!ACCEPTED.includes(f.type)) errors.push(`${f.name}: apenas imagens e PDF`)
    else if (f.size > MAX_FILE_BYTES) errors.push(`${f.name}: maior que 10 MB`)
    else ok.push(f)
  }
  return { ok, errors }
}
