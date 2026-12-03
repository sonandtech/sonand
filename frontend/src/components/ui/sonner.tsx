import { Toaster as Sonner, type ToasterProps } from 'sonner'
import { useTheme } from '@/lib/theme'

function Toaster(props: ToasterProps) {
  const { isDark } = useTheme()
  return <Sonner position="top-right" richColors closeButton theme={isDark ? 'dark' : 'light'} {...props} />
}

export { Toaster }
