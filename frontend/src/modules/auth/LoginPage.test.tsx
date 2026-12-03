import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AuthProvider } from '@/lib/auth'
import { App } from '@/App'

function mockApi(routes: Record<string, (init?: RequestInit) => [number, unknown]>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const path = url.replace(/^\/api/, '').split('?')[0]
    const handler = routes[`${init?.method ?? 'GET'} ${path}`]
    const [status, body] = handler ? handler(init) : [404, { detail: 'Not Found' }]
    return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

const tenant = { slug: 'acme', name: 'Acme Ltda', status: 'active', dev_login: false, microsoft: false }
const renderApp = () =>
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </QueryClientProvider>,
  )

beforeEach(() => localStorage.clear())
afterEach(() => vi.unstubAllGlobals())

test('login mostra a empresa e exibe erro de senha sem derrubar a tela', async () => {
  mockApi({
    'GET /tenant': () => [200, tenant],
    'POST /auth/login': () => [401, { detail: 'E-mail ou senha inválidos' }],
  })
  renderApp()
  expect(await screen.findByText('Acme Ltda')).toBeInTheDocument()
  expect(screen.queryByText('Entrar com Microsoft')).not.toBeInTheDocument()
  await userEvent.type(screen.getByLabelText('E-mail'), 'ana@acme.com')
  await userEvent.type(screen.getByLabelText('Senha'), 'errada')
  await userEvent.click(screen.getByRole('button', { name: 'Entrar' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('E-mail ou senha inválidos')
})

test('empresa suspensa e endereço desconhecido', async () => {
  mockApi({ 'GET /tenant': () => [200, { ...tenant, status: 'suspended' }] })
  const { unmount } = renderApp()
  expect(await screen.findByText('Acesso suspenso')).toBeInTheDocument()
  unmount()
  mockApi({})
  renderApp()
  expect(await screen.findByText('Empresa não encontrada')).toBeInTheDocument()
})

test('botão Microsoft aparece quando a empresa tem diretório vinculado', async () => {
  mockApi({ 'GET /tenant': () => [200, { ...tenant, microsoft: true, ms_client_id: 'x' }] })
  vi.doMock('@azure/msal-browser', () => ({
    PublicClientApplication: class {
      initialize = async () => {}
      handleRedirectPromise = async () => null
    },
  }))
  renderApp()
  await waitFor(() => expect(screen.getByText('Entrar com Microsoft')).toBeInTheDocument())
})
