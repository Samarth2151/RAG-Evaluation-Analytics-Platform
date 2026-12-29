import { Download } from "lucide-react";
import { useState } from "react";

import Button from "../ui/Button";
import { useToast } from "../../hooks/useToast";
import { reportsApi, type ReportFormat, type ReportResource } from "../../services/reports";

const formats: ReportFormat[] = ["csv", "json", "pdf"];

export default function ReportDownloads({
  resource,
  id
}: {
  resource: ReportResource;
  id: string;
}) {
  const { notify } = useToast();
  const [downloading, setDownloading] = useState<ReportFormat | null>(null);

  const download = async (format: ReportFormat) => {
    if (downloading) return;
    setDownloading(format);
    try {
      await reportsApi.download(resource, id, format);
      notify("success", `${format.toUpperCase()} report downloaded.`);
    } catch (error) {
      notify("error", error instanceof Error ? error.message : "Report download failed.");
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="flex flex-wrap gap-2" aria-label="Download reports">
      {formats.map((format) => (
        <Button
          key={format}
          type="button"
          loading={downloading === format}
          disabled={downloading !== null}
          onClick={() => void download(format)}
          aria-label={`Download ${format.toUpperCase()} report`}
        >
          <Download size={13} aria-hidden="true" />
          {format.toUpperCase()}
        </Button>
      ))}
    </div>
  );
}
