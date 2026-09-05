import Dialog from "@/components/Dialog";

export interface ConfirmDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description?: string;
  confirmLabel?: string;
  cancelLabel?: string;
  danger?: boolean;
  loading?: boolean;
}

/** Thin wrapper over the existing Dialog for the yes/no confirm case
 * (ADMIN_PANEL_BUILD.md Phase 2) — e.g. "retire this chapter?", "delete this
 * batch?". Reuses Dialog's own primaryAction/secondaryAction footer rather
 * than a second modal implementation. */
export default function ConfirmDialog({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  danger = false,
  loading = false,
}: ConfirmDialogProps) {
  return (
    <Dialog
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={description}
      size="sm"
      secondaryAction={{ label: cancelLabel, onClick: onClose, variant: "secondary", disabled: loading }}
      primaryAction={{
        label: confirmLabel,
        onClick: onConfirm,
        variant: danger ? "danger" : "primary",
        loading,
      }}
    >
      <></>
    </Dialog>
  );
}
