import { Component, type ErrorInfo, type ReactNode } from "react";

interface State { error: Error | null }

/** Prevents a render error anywhere from producing a blank white page. */
export class ErrorBoundary extends Component<{ children: ReactNode; resetKey?: string }, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("SLEEVE AI render error:", error, info.componentStack);
  }

  componentDidUpdate(prev: { resetKey?: string }) {
    if (prev.resetKey !== this.props.resetKey && this.state.error) this.setState({ error: null });
  }

  render() {
    if (!this.state.error) return this.props.children;
    return (
      <div className="mx-auto max-w-lg px-6 py-20 text-center">
        <p className="eyebrow mb-3">Application error</p>
        <h1 className="font-serif text-2xl text-ink">This view failed to load</h1>
        <p className="mt-3 text-sm text-muted">{this.state.error.message}</p>
        <div className="mt-6 flex justify-center gap-2">
          <button className="btn-secondary" onClick={() => this.setState({ error: null })}>Try again</button>
          <a className="btn-primary" href="/">Go to dashboard</a>
        </div>
      </div>
    );
  }
}
