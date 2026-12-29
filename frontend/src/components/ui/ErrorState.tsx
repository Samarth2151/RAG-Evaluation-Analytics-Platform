import { CircleAlert, RefreshCw } from "lucide-react";

import Button from "./Button";

export default function ErrorState({
  message,
  onRetry
}: {
  message: string;
  onRetry?: () => void;
}) {
  return (
    <div role="alert" className="flex flex-col items-center px-5 py-10 text-center">
      <CircleAlert size={20} className="mb-3 text-rose-300" aria-hidden="true" />
      <p className="max-w-xl text-sm font-medium text-slate-200">Could not load this data</p>
      <p className="mt-1.5 max-w-xl text-xs leading-relaxed text-slate-500">{message}</p>
      {onRetry && (
        <Button className="mt-4" onClick={onRetry}>
          <RefreshCw size={14} aria-hidden="true" />
          Try again
        </Button>
      )}
    </div>
  );
}
