import { useEffect, useId, useRef } from 'react'

export function ConfirmDialog({ title, description, confirmLabel, cancelLabel = 'Cancel', onConfirm, onCancel }: {
  title: string; description: string; confirmLabel: string; cancelLabel?: string; onConfirm: () => void; onCancel: () => void
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  const cancel = useRef<HTMLButtonElement>(null)
  const titleId = useId()
  const descriptionId = useId()

  useEffect(() => {
    const element = dialog.current
    const trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null
    if (!element) return
    element.showModal()
    cancel.current?.focus()
    return () => {
      element.close()
      if (trigger?.isConnected) trigger.focus()
    }
  }, [])

  return <dialog ref={dialog} className="confirm-dialog" aria-labelledby={titleId} aria-describedby={descriptionId}
    onCancel={event => { event.preventDefault(); onCancel() }}>
    <h2 id={titleId}>{title}</h2><p id={descriptionId}>{description}</p>
    <div className="job-actions">
      <button type="button" className="button secondary" ref={cancel} onClick={onCancel}>{cancelLabel}</button>
      <button type="button" className="button danger-button" onClick={onConfirm}>{confirmLabel}</button>
    </div>
  </dialog>
}
