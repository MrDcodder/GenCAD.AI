import { useEffect, useRef, useState } from 'react';
import { Loader2 } from 'lucide-react';
import { CadWorkspace } from './components/CadWorkspace';
import { ErrorBoundary } from './components/ErrorBoundary';
import { LandingPage } from './components/LandingPage';
import { AuthProvider, useAuth } from './context/AuthContext';

function AppRouter() {
  const { user, authReady } = useAuth();
  const [route, setRoute] = useState<'landing' | 'workspace'>(() =>
    window.location.pathname === '/studio' || window.location.hash === '#/studio'
      ? 'workspace'
      : 'landing'
  );
  const prevUidRef = useRef<string | null>(null);

  // Redirect to the main CAD workspace when signing in, and back to website when signed out
  useEffect(() => {
    if (!authReady) return;
    const currentUid = user?.uid ?? null;
    if (currentUid && prevUidRef.current !== currentUid) {
      setRoute('workspace');
      if (window.location.pathname !== '/studio') {
        window.history.replaceState({}, '', '/studio');
      }
    } else if (!currentUid && route === 'workspace') {
      setRoute('landing');
      window.history.replaceState({}, '', '/');
    }
    prevUidRef.current = currentUid;
  }, [authReady, user, route]);

  if (!authReady) {
    return (
      <div className="min-h-screen bg-[#111214] text-[#a1a6b0] flex items-center justify-center">
        <div className="flex items-center gap-2.5 text-sm">
          <Loader2 className="w-4 h-4 animate-spin text-[#10b981]" />
          <span>Starting GenCAD.AI...</span>
        </div>
      </div>
    );
  }

  if (user && route === 'workspace') {
    return (
      <CadWorkspace
        onBackToWebsite={() => {
          setRoute('landing');
          window.history.pushState({}, '', '/');
        }}
      />
    );
  }

  return (
    <LandingPage
      onEnterWorkspace={() => {
        if (user) {
          setRoute('workspace');
          window.history.pushState({}, '', '/studio');
        }
      }}
    />
  );
}

export default function App() {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <AppRouter />
      </AuthProvider>
    </ErrorBoundary>
  );
}
