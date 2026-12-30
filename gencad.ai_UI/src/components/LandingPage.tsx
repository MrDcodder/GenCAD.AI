import { useState } from 'react';
import { ArrowRight, Code2, Layers, SlidersHorizontal, Sparkles } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

interface LandingPageProps {
  onEnterWorkspace: () => void;
}

function GoogleMark({ className = 'w-4 h-4' }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.49 12.27c0-.79-.07-1.54-.19-2.27H12v4.51h6.47c-.29 1.48-1.14 2.73-2.4 3.58v3h3.86c2.26-2.09 3.56-5.17 3.56-8.82z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.86-3c-1.08.72-2.45 1.16-4.07 1.16-3.13 0-5.78-2.11-6.73-4.96H1.29v3.09C3.26 21.3 7.31 24 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.27 14.29c-.25-.72-.38-1.49-.38-2.29s.14-1.57.38-2.29V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.98-3.09z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.98 3.09c.95-2.85 3.6-4.96 6.73-4.96z"
      />
    </svg>
  );
}

function ImageSlot({
  src,
  alt,
  className = '',
}: {
  src: string;
  alt: string;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);

  if (failed) {
    return (
      <div
        className={`flex items-center justify-center bg-[#1b1d21] text-[#6f747e] border border-[#2a2c31] ${className}`}
      >
        <div className="text-center p-6 space-y-2">
          <Layers className="w-8 h-8 mx-auto text-[#10b981]/70" />
          <p className="text-xs font-medium text-[#a1a6b0]">{alt}</p>
        </div>
      </div>
    );
  }

  return (
    <img
      src={src}
      alt={alt}
      referrerPolicy="no-referrer"
      onError={() => setFailed(true)}
      className={`object-cover ${className}`}
    />
  );
}

export function LandingPage({ onEnterWorkspace }: LandingPageProps) {
  const { user, authBusy, authError, clearAuthError, signInWithGoogle } = useAuth();

  const handleAuthAction = async () => {
    if (user) {
      onEnterWorkspace();
      return;
    }
    const ok = await signInWithGoogle();
    if (ok) {
      onEnterWorkspace();
    }
  };

  return (
    <div className="min-h-screen bg-[#111214] text-[#f1f3f5] flex flex-col">
      {/* Top Bar Contract: exactly 3 zones */}
      <header className="sticky top-0 z-40 h-16 border-b border-[#222428] bg-[#111214]/95">
        <div className="max-w-[1200px] mx-auto h-full px-6 flex items-center justify-between gap-8">
          {/* Zone 1: Single text wordmark */}
          <a
            href="#top"
            className="font-display text-lg font-bold tracking-tight text-[#f1f3f5] whitespace-nowrap shrink-0"
          >
            GenCAD.AI
          </a>

          {/* Zone 2: 4 single-line nav links */}
          <nav className="hidden md:flex items-center gap-8 text-sm font-medium text-[#a1a6b0]">
            <a
              href="#platform"
              className="hover:text-[#f1f3f5] transition-colors whitespace-nowrap shrink-0"
            >
              Platform
            </a>
            <a
              href="#capabilities"
              className="hover:text-[#f1f3f5] transition-colors whitespace-nowrap shrink-0"
            >
              Capabilities
            </a>
            <a
              href="#workflow"
              className="hover:text-[#f1f3f5] transition-colors whitespace-nowrap shrink-0"
            >
              Workflow
            </a>
            <a
              href="#about"
              className="hover:text-[#f1f3f5] transition-colors whitespace-nowrap shrink-0"
            >
              About
            </a>
          </nav>

          {/* Zone 3: 1 primary action */}
          <button
            type="button"
            disabled={authBusy}
            onClick={() => void handleAuthAction()}
            className="inline-flex items-center gap-2 px-4 py-2 text-sm font-medium rounded-md bg-[#f1f3f5] text-[#111214] hover:bg-white transition-colors whitespace-nowrap shrink-0 disabled:opacity-60 cursor-pointer"
          >
            {user ? (
              <>
                Open Workspace
                <ArrowRight className="w-4 h-4" />
              </>
            ) : (
              <>
                <GoogleMark className="w-4 h-4" />
                {authBusy ? 'Signing in...' : 'Sign in with Google'}
              </>
            )}
          </button>
        </div>
      </header>

      <main id="top" className="flex-1">
        {/* Hero Section */}
        <section id="platform" className="border-b border-[#222428]">
          <div className="max-w-[1200px] mx-auto px-6 py-16 lg:py-24">
            <div className="grid lg:grid-cols-12 gap-10 lg:gap-12 items-stretch">
              <div className="lg:col-span-6 flex flex-col justify-center space-y-6">
                <p className="text-xs font-medium tracking-wide text-[#a1a6b0]">
                  Parametric 3D CAD &middot; Browser Workspace &middot; Real-time Geometry Code
                </p>

                <h1
                  className="font-display font-bold tracking-tight text-[#f1f3f5] leading-[1.08]"
                  style={{ fontSize: 'clamp(2.25rem, 4vw, 3.65rem)', textWrap: 'balance' }}
                >
                  Precision mechanical CAD, driven by natural language.
                </h1>

                <p className="text-base text-[#a1a6b0] leading-relaxed max-w-[56ch]">
                  GenCAD.AI brings parametric modeling, live feature trees, editable geometry code,
                  and conversational part generation into a single dark-studio viewport. Describe
                  brackets, flanges, gears, or enclosures and refine every dimension directly in 3D.
                </p>

                {authError && (
                  <div
                    role="alert"
                    className="rounded-md border border-red-500/40 bg-red-950/30 px-4 py-3 text-sm text-red-200 flex items-start justify-between gap-4"
                  >
                    <span>{authError}</span>
                    <button
                      type="button"
                      onClick={clearAuthError}
                      className="text-xs text-red-300 hover:text-white shrink-0 cursor-pointer"
                    >
                      Dismiss
                    </button>
                  </div>
                )}

                <div className="flex flex-wrap items-center gap-4 pt-2">
                  <button
                    type="button"
                    disabled={authBusy}
                    onClick={() => void handleAuthAction()}
                    className="inline-flex items-center gap-2.5 px-6 py-3 text-sm font-semibold rounded-md bg-[#10b981] text-[#051a12] hover:bg-[#0ea572] transition-colors whitespace-nowrap shrink-0 disabled:opacity-60 cursor-pointer"
                  >
                    {user ? (
                      <>
                        Launch GenCAD.AI Studio
                        <ArrowRight className="w-4 h-4" />
                      </>
                    ) : (
                      <>
                        <GoogleMark className="w-4 h-4" />
                        {authBusy ? 'Connecting Google...' : 'Continue with Google'}
                      </>
                    )}
                  </button>

                  <a
                    href="#capabilities"
                    className="inline-flex items-center gap-1.5 px-4 py-3 text-sm font-medium text-[#d4d7de] hover:text-white transition-colors whitespace-nowrap shrink-0"
                  >
                    Explore capabilities
                    <ArrowRight className="w-4 h-4" />
                  </a>
                </div>
              </div>

              <div className="lg:col-span-6 flex">
                <div className="relative w-full rounded-lg overflow-hidden border border-[#2a2c31] bg-[#161719] min-h-[300px] lg:min-h-[420px]">
                  <ImageSlot
                    src="/src/assets/images/gencad_hero_assembly_1798449208984.jpg"
                    alt="CNC-machined planetary gear and aerospace aluminum bracket modeled in GenCAD.AI"
                    className="w-full h-full lg:h-full object-cover"
                  />
                  <div className="absolute inset-x-0 bottom-0 h-28 bg-gradient-to-t from-[#111214]/90 via-[#111214]/45 to-transparent flex items-end p-5">
                    <div className="flex items-center gap-3 text-xs text-[#d4d7de]">
                      <span className="font-medium">Planetary actuator assembly</span>
                      <span aria-hidden="true" className="text-[#6f747e]">
                        &middot;
                      </span>
                      <span className="font-mono tabular-nums text-[#a1a6b0]">6061-T6 / Steel</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Full-width specification strip below hero split */}
            <div className="mt-12 pt-8 border-t border-[#222428] grid grid-cols-2 md:grid-cols-4 gap-8">
              <div>
                <p className="font-mono text-2xl font-semibold text-[#f1f3f5] tabular-nums">11</p>
                <p className="text-xs text-[#a1a6b0] mt-1">Parametric solid &amp; gear primitives</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-[#f1f3f5] tabular-nums">3</p>
                <p className="text-xs text-[#a1a6b0] mt-1">Reference datum planes (XZ, XY, YZ)</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-[#f1f3f5] tabular-nums">STL / KCL</p>
                <p className="text-xs text-[#a1a6b0] mt-1">Direct mesh and script export formats</p>
              </div>
              <div>
                <p className="font-mono text-2xl font-semibold text-[#f1f3f5] tabular-nums">100%</p>
                <p className="text-xs text-[#a1a6b0] mt-1">Browser-based WebGL studio, zero install</p>
              </div>
            </div>
          </div>
        </section>

        {/* Capabilities Bento Grid */}
        <section id="capabilities" className="border-b border-[#222428]">
          <div className="max-w-[1200px] mx-auto px-6 py-20 lg:py-24">
            <div className="max-w-2xl space-y-3 mb-12">
              <h2 className="font-display text-3xl font-bold tracking-tight text-[#f1f3f5]">
                Engineered for iterative hardware design
              </h2>
              <p className="text-base text-[#a1a6b0] leading-relaxed">
                Every generated model stays parametric. Adjust exact millimeter dimensions in the
                feature tree, edit the underlying script, or ask for targeted revisions in plain
                English.
              </p>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              {/* Wide card 1 */}
              <article className="md:col-span-2 rounded-lg border border-[#2a2c31] bg-[#17181b] overflow-hidden flex flex-col">
                <div className="h-64 md:h-72 overflow-hidden bg-[#161719]">
                  <ImageSlot
                    src="/src/assets/images/gencad_capability_bracket_1798449210069.jpg"
                    alt="Topology-optimized robotics actuator joint"
                    className="w-full h-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-2 flex-1">
                  <div className="flex items-center justify-between gap-4">
                    <h3 className="font-display text-lg font-semibold text-[#f1f3f5]">
                      01. Natural-Language Part Generation
                    </h3>
                    <Sparkles className="w-4 h-4 text-[#10b981] shrink-0" aria-hidden="true" />
                  </div>
                  <p className="text-sm text-[#a1a6b0] leading-relaxed max-w-[65ch]">
                    Describe mechanical parts, assemblies, bolt patterns, teeth counts, or wall
                    thicknesses. GenCAD.AI builds structured multi-part geometry directly inside the
                    viewport while keeping existing parts intact across revisions.
                  </p>
                </div>
              </article>

              {/* Card 2 */}
              <article className="rounded-lg border border-[#2a2c31] bg-[#17181b] overflow-hidden flex flex-col">
                <div className="h-64 md:h-72 overflow-hidden bg-[#161719]">
                  <ImageSlot
                    src="/src/assets/images/gencad_capability_flange_1798449208649.jpg"
                    alt="CNC-machined titanium mounting flange with bolt circle"
                    className="w-full h-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-2 flex-1">
                  <div className="flex items-center justify-between gap-4">
                    <h3 className="font-display text-lg font-semibold text-[#f1f3f5]">
                      02. Live Feature Tree
                    </h3>
                    <SlidersHorizontal className="w-4 h-4 text-[#a1a6b0] shrink-0" aria-hidden="true" />
                  </div>
                  <p className="text-sm text-[#a1a6b0] leading-relaxed">
                    Inspect datum planes, sketches, regions, and solids. Edit numeric parameters in
                    millimeters, centimeters, or inches with instant viewport regeneration.
                  </p>
                </div>
              </article>

              {/* Card 3 */}
              <article className="rounded-lg border border-[#2a2c31] bg-[#17181b] overflow-hidden flex flex-col">
                <div className="h-56 overflow-hidden bg-[#161719]">
                  <ImageSlot
                    src="/src/assets/images/gencad_capability_enclosure_1798449207165.jpg"
                    alt="Machined aluminum finned heat sink electronics enclosure"
                    className="w-full h-full object-cover"
                  />
                </div>
                <div className="p-6 space-y-2 flex-1">
                  <div className="flex items-center justify-between gap-4">
                    <h3 className="font-display text-lg font-semibold text-[#f1f3f5]">
                      03. Export-Ready Output
                    </h3>
                    <Layers className="w-4 h-4 text-[#a1a6b0] shrink-0" aria-hidden="true" />
                  </div>
                  <p className="text-sm text-[#a1a6b0] leading-relaxed">
                    Export clean ASCII STL meshes for 3D printing and prototyping, download
                    parametric `.kcl` scripts, or capture crisp viewport snapshots.
                  </p>
                </div>
              </article>

              {/* Wide card 4: Code synchronization */}
              <article className="md:col-span-2 rounded-lg border border-[#2a2c31] bg-[#17181b] p-6 md:p-8 flex flex-col justify-between gap-6">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-4">
                    <h3 className="font-display text-lg font-semibold text-[#f1f3f5]">
                      04. Bidirectional Parametric Script Editor
                    </h3>
                    <Code2 className="w-4 h-4 text-[#10b981] shrink-0" aria-hidden="true" />
                  </div>
                  <p className="text-sm text-[#a1a6b0] leading-relaxed max-w-[65ch]">
                    Every change in the 3D scene stays synced with a clean, readable geometry script
                    in the left Text Editor. Edit variable assignments directly and apply updates
                    with zero manual recalculation.
                  </p>
                </div>

                <div className="rounded-md border border-[#2a2c31] bg-[#111214] p-4 font-mono text-xs leading-6 text-[#d4d7de] overflow-x-auto">
                  <div className="text-[#6f747e]">// Mounting Flange — Parametric CAD Script</div>
                  <div>
                    <span className="text-[#93c5fd]">@settings</span>(defaultLengthUnit = mm)
                  </div>
                  <div className="mt-2">
                    <span className="text-[#f1f3f5]">outerRadius</span> ={' '}
                    <span className="text-[#10b981]">7.500</span>
                  </div>
                  <div>
                    <span className="text-[#f1f3f5]">boreRadius</span> ={' '}
                    <span className="text-[#10b981]">3.000</span>
                  </div>
                  <div>
                    <span className="text-[#f1f3f5]">boltHoles</span> ={' '}
                    <span className="text-[#10b981]">6.000</span>
                  </div>
                  <div className="mt-2 text-[#a1a6b0]">
                    flangeBase = mountingFlange(outerRadius, boreRadius, boltHoles)
                  </div>
                </div>
              </article>
            </div>
          </div>
        </section>

        {/* Workflow & About Section */}
        <section id="workflow" className="border-b border-[#222428]">
          <div className="max-w-[1200px] mx-auto px-6 py-20 lg:py-24 grid lg:grid-cols-12 gap-12">
            <div id="about" className="lg:col-span-5 space-y-5">
              <h2 className="font-display text-3xl font-bold tracking-tight text-[#f1f3f5]">
                About GenCAD.AI
              </h2>
              <p className="text-sm text-[#a1a6b0] leading-relaxed">
                Traditional CAD tools demand hours of manual constraint sketching before a single
                prototype takes shape. Purely generative mesh tools produce uneditable geometry
                that fails in real engineering workflows.
              </p>
              <p className="text-sm text-[#a1a6b0] leading-relaxed">
                GenCAD.AI bridges both worlds. When you sign in with Google, your workspace opens to
                a focused dark CAD studio with your own cloud-saved project files, editable feature
                trees, live geometry scripts, and an integrated modeling assistant tailored for fast
                mechanical iteration.
              </p>
            </div>

            <div className="lg:col-span-7 divide-y divide-[#222428] border-y border-[#222428]">
              {[
                {
                  step: '01',
                  title: 'Sign in with Google',
                  desc: 'Authenticate securely to unlock your private workspace and keep every CAD project and revision history synced across sessions.',
                },
                {
                  step: '02',
                  title: 'Start from a prompt or preset library',
                  desc: 'Begin with a blank 10 mm reference box, load a machined template like a spur gear or mounting flange, or describe a custom part.',
                },
                {
                  step: '03',
                  title: 'Inspect, measure, and refine parameters',
                  desc: 'Orbit smoothly with the interactive 3D View Cube, toggle XZ/XY/YZ datum planes, and adjust dimensions directly from the Feature Tree or Text Editor.',
                },
                {
                  step: '04',
                  title: 'Export for fabrication or review',
                  desc: 'Save designs to your cloud project list, download `.stl` meshes or `.kcl` geometry code, and capture crisp viewport snapshots.',
                },
              ].map((item) => (
                <div key={item.step} className="py-6 flex gap-6 items-start">
                  <span className="font-mono text-sm text-[#10b981] tabular-nums shrink-0 pt-0.5">
                    {item.step}
                  </span>
                  <div className="space-y-1">
                    <h3 className="font-display text-base font-semibold text-[#f1f3f5]">
                      {item.title}
                    </h3>
                    <p className="text-sm text-[#a1a6b0] leading-relaxed">{item.desc}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Bottom Conversion Section */}
        <section className="py-20 lg:py-24">
          <div className="max-w-[1200px] mx-auto px-6 flex flex-col md:flex-row md:items-center md:justify-between gap-8">
            <div className="space-y-2 max-w-xl">
              <h2 className="font-display text-2xl md:text-3xl font-bold tracking-tight text-[#f1f3f5]">
                Ready to open the studio?
              </h2>
              <p className="text-sm text-[#a1a6b0] leading-relaxed">
                Sign in with your Google account to launch the GenCAD.AI parametric workspace and
                start modeling immediately.
              </p>
            </div>
            <button
              type="button"
              disabled={authBusy}
              onClick={() => void handleAuthAction()}
              className="inline-flex items-center justify-center gap-2.5 px-6 py-3 text-sm font-semibold rounded-md bg-[#10b981] text-[#051a12] hover:bg-[#0ea572] transition-colors whitespace-nowrap shrink-0 disabled:opacity-60 cursor-pointer"
            >
              {user ? (
                <>
                  Open GenCAD.AI Studio
                  <ArrowRight className="w-4 h-4" />
                </>
              ) : (
                <>
                  <GoogleMark className="w-4 h-4" />
                  {authBusy ? 'Signing in...' : 'Sign in with Google'}
                </>
              )}
            </button>
          </div>
        </section>
      </main>

      {/* Quiet Footer */}
      <footer className="border-t border-[#222428] py-8">
        <div className="max-w-[1200px] mx-auto px-6 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-[#6f747e]">
          <span className="font-display font-semibold text-[#d4d7de]">GenCAD.AI</span>
          <div className="flex items-center gap-6">
            <a href="#platform" className="hover:text-[#d4d7de] transition-colors">
              Platform
            </a>
            <a href="#capabilities" className="hover:text-[#d4d7de] transition-colors">
              Capabilities
            </a>
            <a href="#workflow" className="hover:text-[#d4d7de] transition-colors">
              Workflow
            </a>
            <a href="#about" className="hover:text-[#d4d7de] transition-colors">
              About
            </a>
          </div>
          <span>&copy; 2026 GenCAD.AI</span>
        </div>
      </footer>
    </div>
  );
}
