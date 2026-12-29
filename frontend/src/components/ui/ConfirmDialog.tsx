import { TriangleAlert } from "lucide-react";

import Button from "./Button";
import Modal from "./Modal";

export default function ConfirmDialog({
  title,
  description,
  confirmLabel = "Delete",
  onCancel,
  onConfirm,
  loading = false
}: {
  title: string;
  description: string;
  confirmLabel?: string;
  onCancel: () => void;
  onConfirm: () => void;
  loading?: boolean;
}) {
  return (
    <Modal title={title} onClose={onCancel}>
      <div className="flex gap-3">
        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-rose-500/10 text-rose-300">
          <TriangleAlert size={18} />
        </div>
        <p className="text-sm leading-relaxed text-slate-400">{description}</p>
      </div>
      <div className="mt-6 flex justify-end gap-2">
        <Button onClick={onCancel}>Cancel</Button>
        <Button variant="danger" loading={loading} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </Modal>
  );
}
