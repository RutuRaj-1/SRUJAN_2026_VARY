import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  description?: string;
  breadcrumb?: string[];
  badge?: string;
  action?: ReactNode;
}

export function PageHeader({
  title,
  description,
  action,
}: PageHeaderProps) {
  return (
    <div className="pb-4 mb-5 border-b border-[#CAD9E4]/80 flex flex-col sm:flex-row sm:items-end justify-between gap-4 min-w-0">
      <div className="space-y-1.5 min-w-0">
        <h1 className="font-sans text-2xl sm:text-3xl font-bold tracking-tight leading-snug text-[#1B365D] wrap-anywhere">
          {title}
        </h1>
        {description ? (
          <p className="font-sans text-sm sm:text-base text-[#475569] leading-relaxed max-w-2xl">
            {description}
          </p>
        ) : null}
      </div>

      {action ? (
        <div className="self-start sm:self-end shrink-0">{action}</div>
      ) : null}
    </div>
  );
}
