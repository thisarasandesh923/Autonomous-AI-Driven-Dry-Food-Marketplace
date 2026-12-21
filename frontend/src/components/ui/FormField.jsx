export function FormField({
  id,
  label,
  error,
  children,
  liveError = false,
  hint,
}) {
  return (
    <div className="flex flex-col gap-(--field-label-gap)">
      <label className="text-label font-semibold leading-label" htmlFor={id}>
        {label}
      </label>
      {children}
      {(error || liveError) && (
        <p
          id={`${id}-error`}
          aria-live={liveError ? 'polite' : undefined}
          className={`text-small leading-body ${error ? 'text-error' : 'text-text-secondary'}`}
        >
          {error || hint}
        </p>
      )}
    </div>
  )
}
