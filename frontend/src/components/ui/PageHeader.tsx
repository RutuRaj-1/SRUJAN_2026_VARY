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
    <div className="pb-5 mb-6 border-b-2 sm:border-b-[3px] border-black flex flex-col xl:flex-row xl:items-end justify-between gap-4 min-w-0">
      <div className="space-y-2 min-w-0">
        {breadcrumb && breadcrumb.length > 0 ? (
          <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-xs font-mono font-bold uppercase">
            {breadcrumb.map((segment, index) => {
              const isLast = index === breadcrumb.length - 1;
              return (
                <span key={`${segment}-${index}`} className="inline-flex items-center gap-1.5">
                  {index > 0 ? <span aria-hidden="true">/</span> : null}
                  <span
                    className={
                      isLast
                        ? "bg-white px-1.5 py-0.5 border border-black text-black"
                        : "text-[#555555]"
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
          <h1 className="font-sans text-2xl sm:text-3xl lg:text-[2.25rem] font-black tracking-tight leading-tight text-[#111111]">
            {title}
          </h1>
          {badge ? (
            <span className="bg-black text-white px-2.5 py-0.5 text-xs font-mono font-bold border-2 border-black shadow-[1px_1px_0px_0px_#111111] uppercase tracking-wider whitespace-nowrap">
              {badge}
            </span>
          ) : null}
        </div>

        {description ? (
          <p className="font-sans text-sm sm:text-base text-[#222222] leading-relaxed max-w-3xl">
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
