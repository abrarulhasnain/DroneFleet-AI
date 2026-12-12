import { Component } from "react";

// If a component below crashes, this shows a message instead of a white screen
export default class ErrorBoundary extends Component {
  state = { hasError: false, message: "" };

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unknown error" };
  }

  render() {
    if (!this.state.hasError) return this.props.children;

    return (
      <div className="flex h-full items-center justify-center p-6">
        <div className="max-w-md rounded-xl border border-bad/30 bg-bad/10 p-6 text-center">
          <p className="text-base font-semibold text-bad">Something went wrong</p>
          <p className="mt-2 text-sm text-mute">{this.state.message}</p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 rounded-lg border border-bad/40 px-4 py-2 text-sm font-medium text-bad hover:bg-bad/10"
          >
            Reload page
          </button>
        </div>
      </div>
    );
  }
}