interface LoadingStateProps {
  label: string;
}

export function LoadingState({ label }: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="border-2 border-black bg-[#E8E5DA] p-6 shadow-[3px_3px_0px_0px_#111111] flex items-center gap-4"
    >
      <div className="w-6 h-6 bg-black animate-pulse shrink-0" aria-hidden="true" />
      <span className="font-mono text-sm font-bold uppercase tracking-wider text-black">
        {label}
      </span>
    </div>
  );
}
