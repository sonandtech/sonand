import { buildQuery } from './api'

describe('buildQuery', () => {
  it('repete chaves de arrays e ignora vazios', () => {
    expect(buildQuery({ status: ['open', 'resolved'], q: '', page: 2, assignee: undefined })).toBe(
      '?status=open&status=resolved&page=2',
    )
    expect(buildQuery({})).toBe('')
  })
})
