interface LoadingStateProps {
  label: string;
}

export function LoadingState({ label }: LoadingStateProps) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="border border-[#CAD9E4] rounded-[12px] bg-[#E3F2FD] p-6 shadow-sm flex items-center gap-4"
    >
      <div className="w-6 h-6 rounded-[6px] bg-[#075A92] animate-pulse shrink-0" aria-hidden="true" />
      <span className="font-sans text-base font-semibold text-[#1B365D]">
        {label}
      </span>
    </div>
  );
}
