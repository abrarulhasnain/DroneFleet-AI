import { Component } from "react";

// Agar neeche koi component crash ho, to white screen ki jagah yeh dikhta hai
export default class ErrorBoundary extends Component {
  state = { hasError: false, message: "" };

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || "Unknown error" };
  }

  render() {
    if (!this.state.hasError) return this.props.children;

    return (
      <div className="flex h-full items-center justify-center p-6">
        <div className="max-w-md rounded-2xl border border-red-500/40 bg-red-500/10 p-6 text-center">
          <p className="text-lg font-bold text-red-300">Kuch gadbad ho gayi</p>
          <p className="mt-2 text-sm text-red-200/80">{this.state.message}</p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 rounded-xl border border-red-400/50 px-4 py-2 text-sm font-semibold text-red-200 hover:bg-red-500/10"
          >
            Page reload karo
          </button>
        </div>
      </div>
    );
  }
}