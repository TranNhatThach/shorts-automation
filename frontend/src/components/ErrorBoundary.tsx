import React from "react";

interface State {
  hasError: boolean;
  message: string;
}

export class ErrorBoundary extends React.Component<{ children: React.ReactNode }, State> {
  state: State = { hasError: false, message: "" };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, message: error.message || "Unexpected rendering error" };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen flex items-center justify-center p-6 bg-slate-50 dark:bg-[#071a15]">
          <div className="max-w-md w-full rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-7 shadow-[0_8px_32px_rgba(0,0,0,0.08)] text-center">
            <h2 className="text-lg font-bold mb-2">Đã xảy ra lỗi giao diện</h2>
            <p className="text-sm text-slate-600 dark:text-emerald-200/80 mb-5">{this.state.message}</p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="px-4 py-2 rounded-xl bg-amber-400 text-slate-950 font-semibold text-sm hover:opacity-90 cursor-pointer"
            >
              Tải lại Studio
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
