import Link from "next/link"
import { MessageSquare, ShieldCheck, Sparkles } from "lucide-react"

type AuthShellProps = {
  eyebrow: string
  title: string
  description: string
  children: React.ReactNode
  footer: React.ReactNode
}

export function AuthShell({ eyebrow, title, description, children, footer }: AuthShellProps) {
  return (
    <main className="min-h-screen bg-background px-4 py-8 text-foreground sm:px-6 lg:px-10">
      <div className="mx-auto grid min-h-[calc(100vh-4rem)] max-w-6xl overflow-hidden rounded-3xl border border-border bg-panel shadow-2xl lg:grid-cols-[1.1fr_0.9fr]">
        <section className="relative hidden flex-col justify-between overflow-hidden p-10 lg:flex">
          <div className="absolute -right-24 -top-24 h-72 w-72 rounded-full bg-primary/15 blur-3xl" />
          <div className="absolute -bottom-32 -left-24 h-80 w-80 rounded-full bg-primary/10 blur-3xl" />
          <div className="relative">
            <Link href="/signin" className="inline-flex items-center gap-3 text-sm font-semibold">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/15 text-primary">
                <MessageSquare className="h-5 w-5" />
              </span>
              Assembly workspace
            </Link>
          </div>
          <div className="relative max-w-lg">
            <div className="mb-6 flex items-center gap-2 text-xs font-medium uppercase tracking-[0.2em] text-primary">
              <Sparkles className="h-4 w-4" />
              Private by design
            </div>
            <h1 className="text-4xl font-semibold tracking-tight xl:text-5xl">Your work, remembered.</h1>
            <p className="mt-5 text-base leading-7 text-muted-foreground">
              Keep your conversations, models, attachments, and voice notes together in one personal workspace.
            </p>
            <div className="mt-8 grid gap-3 text-sm text-muted-foreground">
              <div className="flex items-center gap-3">
                <ShieldCheck className="h-4 w-4 text-primary" />
                Passwords are stored as salted hashes.
              </div>
              <div className="flex items-center gap-3">
                <ShieldCheck className="h-4 w-4 text-primary" />
                Every account gets an isolated data folder.
              </div>
            </div>
          </div>
          <p className="relative text-xs text-muted-foreground">CAD Assembly Workspace</p>
        </section>

        <section className="flex flex-col justify-center px-6 py-10 sm:px-10 lg:px-14">
          <div className="mx-auto w-full max-w-md">
            <div className="mb-8 lg:hidden">
              <Link href="/signin" className="inline-flex items-center gap-3 text-sm font-semibold">
                <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-primary/15 text-primary">
                  <MessageSquare className="h-5 w-5" />
                </span>
                Assembly workspace
              </Link>
            </div>
            <p className="text-xs font-medium uppercase tracking-[0.2em] text-primary">{eyebrow}</p>
            <h2 className="mt-3 text-3xl font-semibold tracking-tight">{title}</h2>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">{description}</p>
            <div className="mt-8">{children}</div>
            <div className="mt-6 text-center text-sm text-muted-foreground">{footer}</div>
          </div>
        </section>
      </div>
    </main>
  )
}
