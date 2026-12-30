import { Component, ErrorInfo, ReactNode } from 'react';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || 'An unexpected error occurred.' };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Uncaught UI error:', error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-[#111214] text-[#f1f3f5] flex items-center justify-center p-6">
          <div className="max-w-md w-full border border-[#2a2c31] bg-[#17181b] rounded-lg p-6 space-y-4">
            <h1 className="text-lg font-semibold font-display">Workspace interrupted</h1>
            <p className="text-sm text-[#a1a6b0] leading-relaxed">
              GenCAD.AI encountered an error while loading this view. Reloading the page usually resolves it.
            </p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="px-4 py-2 text-sm font-medium bg-[#10b981] hover:bg-[#059669] text-[#051a12] rounded-md transition-colors cursor-pointer"
            >
              Reload GenCAD.AI
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
