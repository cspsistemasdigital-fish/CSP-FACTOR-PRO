import { useId } from 'react'

/** Collapses page filters on narrow screens while keeping them visible on desktop. */
export default function MobileFilterDisclosure({ children, label = 'Filtros' }) {
  const id = useId()

  return (
    <details className="mobile-filter-disclosure">
      <summary aria-controls={id}>
        <i className="bi bi-funnel" aria-hidden="true" />
        {label}
        <i className="bi bi-chevron-down mobile-filter-chevron" aria-hidden="true" />
      </summary>
      <div className="mobile-filter-content" id={id}>
        {children}
      </div>
    </details>
  )
}
