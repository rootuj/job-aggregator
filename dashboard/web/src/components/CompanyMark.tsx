import { companyColor } from '@/lib/jobs'
import { cn } from '@/lib/utils'

export function CompanyMark({ company, className }: { company: string; className?: string }) {
  return (
    <div
      className={cn(
        'flex size-8 shrink-0 items-center justify-center rounded-lg text-sm font-medium',
        companyColor(company),
        className,
      )}
      aria-hidden="true"
    >
      {company.charAt(0).toUpperCase()}
    </div>
  )
}
