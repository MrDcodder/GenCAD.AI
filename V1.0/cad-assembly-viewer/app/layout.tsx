import { Analytics } from '@vercel/analytics/next'
import type { Metadata, Viewport } from 'next'
import { ChatSessionProvider } from '@/components/chat/chat-provider'
import { AuthProvider } from '@/components/auth/auth-provider'
import { TooltipProvider } from '@/components/ui/tooltip'
import './globals.css'

export const metadata: Metadata = {
  title: '3D Assembly Viewer',
  description: 'Web-based CAD / 3D assembly viewer with section, explode, measure, and display tools',
  generator: 'v0.app',
  icons: {
    icon: [
      {
        url: '/icon-light-32x32.png',
        media: '(prefers-color-scheme: light)',
      },
      {
        url: '/icon-dark-32x32.png',
        media: '(prefers-color-scheme: dark)',
      },
      {
        url: '/icon.svg',
        type: 'image/svg+xml',
      },
    ],
    apple: '/apple-icon.png',
  },
}

export const viewport: Viewport = {
  colorScheme: 'dark',
  themeColor: '#0d0f12',
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" className="dark bg-background">
      <body className="antialiased bg-background text-foreground">
        <TooltipProvider>
          <AuthProvider>
            <ChatSessionProvider>{children}</ChatSessionProvider>
          </AuthProvider>
        </TooltipProvider>
        {process.env.NODE_ENV === 'production' && <Analytics />}
      </body>
    </html>
  )
}
