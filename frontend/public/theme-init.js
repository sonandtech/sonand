// Aplica o tema salvo (ou o do sistema) antes do React desenhar a tela.
try {
  var t = localStorage.getItem('sonand-theme')
  if (t === 'dark' || (t !== 'light' && matchMedia('(prefers-color-scheme: dark)').matches))
    document.documentElement.classList.add('dark')
} catch (e) {}
