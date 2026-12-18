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
  breadcrumb,
  badge,
  action,
}: PageHeaderProps) {
  return (
    <div className="pb-5 mb-6 border-b border-[#CAD9E4] flex flex-col xl:flex-row xl:items-end justify-between gap-4 min-w-0">
      <div className="space-y-2.5 min-w-0">
        {breadcrumb && breadcrumb.length > 0 ? (
          <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-sm font-sans font-semibold">
            {breadcrumb.map((segment, index) => {
              const isLast = index === breadcrumb.length - 1;
              return (
                <span key={`${segment}-${index}`} className="inline-flex items-center gap-1.5">
                  {index > 0 ? <span aria-hidden="true" className="text-[#475569]">/</span> : null}
                  <span
                    className={
                      isLast
                        ? "bg-[#E3F2FD] px-2.5 py-0.5 rounded-[8px] border border-[#CAD9E4] text-[#1B365D]"
                        : "text-[#475569]"
                    }
                  >
                    {segment}
                  </span>
                </span>
              );
            })}
          </nav>
        ) : null}

        <div className="flex flex-wrap items-center gap-3 min-w-0">
          <h1 className="font-sans text-2xl sm:text-3xl lg:text-[2.35rem] font-extrabold tracking-tight leading-tight text-[#1B365D]">
            {title}
          </h1>
          {badge ? (
            <span className="bg-[#1B365D] text-white px-3 py-1 rounded-[10px] text-xs font-mono font-semibold tracking-wider uppercase whitespace-nowrap">
              {badge}
            </span>
          ) : null}
        </div>

        {description ? (
          <p className="font-sans text-base sm:text-lg text-[#475569] leading-relaxed max-w-3xl">
            {description}
          </p>
        ) : null}
      </div>

      {action ? (
        <div className="self-start xl:self-end xl:shrink-0">{action}</div>
      ) : null}
    </div>
  );
}
