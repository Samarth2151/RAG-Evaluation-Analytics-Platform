import { useCallback } from "react";
import { Activity, CircleHelp, Server, ShieldCheck } from "lucide-react";

import PageHeader from "../components/PageHeader";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import Panel from "../components/ui/Panel";
import StatusBadge from "../components/ui/StatusBadge";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { systemApi } from "../services/system";
import type {
  ApplicationInfo,
  ConfigurationStatus,
  HealthStatus,
  ReadinessStatus
} from "../types/api";

interface SettingsData {
  info: ApplicationInfo;
  configuration: ConfigurationStatus;
  health: HealthStatus | null;
  readiness: ReadinessStatus | null;
}

export default function SettingsPage() {
  const loadSettings = useCallback(async (): Promise<SettingsData> => {
    const [info, configuration, health, readiness] = await Promise.all([
      systemApi.info(),
      systemApi.status(),
      systemApi.health().catch(() => null),
      systemApi.readiness().catch(() => null)
    ]);
    return { info, configuration, health, readiness };
  }, []);
  const { data, loading, error, refresh } = useAsyncResource(loadSettings);

  return (
    <>
      <PageHeader
        eyebrow="Workspace configuration"
        title="Settings"
        description="Review the public runtime and service status exposed by the backend."
      />
      {error ? (
        <Panel><ErrorState message={error} onRetry={refresh} /></Panel>
      ) : loading || !data ? (
        <Panel><LoadingState label="Checking backend configuration..." /></Panel>
      ) : (
        <div className="space-y-5">
          <section className="grid gap-4 sm:grid-cols-2">
            <StatusPanel
              icon={Server}
              title="Backend connection"
              value={data.health ? <StatusBadge status={data.health.status} /> : <StatusBadge status="disconnected" />}
              detail={
                data.health
                  ? `API ${data.health.api_version} · database ${data.health.database} · Ollama ${data.health.ollama}`
                  : "Health endpoint unavailable. Check the API connection."
              }
            />
            <StatusPanel
              icon={Activity}
              title="Database readiness"
              value={
                data.readiness ? (
                  <StatusBadge status={data.readiness.status} />
                ) : (
                  <StatusBadge status="disconnected" />
                )
              }
              detail={
                data.readiness
                  ? `Database ${data.readiness.database} · Ollama ${data.readiness.ollama}`
                  : "Readiness endpoint unavailable."
              }
            />
          </section>

          <Panel title="Application" description="Values returned by the system information endpoint.">
            <dl className="grid gap-0 divide-y divide-line/80 sm:grid-cols-2 sm:divide-y-0">
              <SettingRow label="Application name" value={data.info.name} />
              <SettingRow label="Application version" value={data.info.version} />
              <SettingRow label="API version" value={data.info.api_version} />
              <SettingRow label="Environment" value={data.configuration.environment} />
              <SettingRow label="Database engine" value={data.configuration.database_engine} />
              <SettingRow label="Log level" value={data.configuration.log_level} />
              <SettingRow label="CORS origin count" value={String(data.configuration.cors_origin_count)} />
              <SettingRow
                label="Custom database URL"
                value={data.configuration.custom_database_url ? "Configured" : "Default"}
              />
            </dl>
          </Panel>

          <Panel title="AI provider configuration" description="Sensitive values are never displayed in this interface.">
            <div className="grid gap-3 p-4 sm:grid-cols-3">
              <UnavailableSetting label="LLM provider" />
              <UnavailableSetting label="Chat model" />
              <UnavailableSetting label="Embedding model" />
            </div>
            <div className="flex gap-2 border-t border-line px-4 py-3.5 text-[11px] leading-relaxed text-slate-500">
              <CircleHelp size={15} className="mt-0.5 shrink-0 text-indigo-300" aria-hidden="true" />
              <p>
                The health endpoint exposes Ollama availability. Model discovery exposes Ollama model identifiers and availability; API keys are never requested or displayed here. Configure providers through the backend environment.
              </p>
            </div>
          </Panel>

          <div className="flex items-start gap-2 rounded-xl border border-emerald-400/10 bg-emerald-400/[0.025] p-4 text-[11px] leading-relaxed text-slate-500">
            <ShieldCheck size={15} className="mt-0.5 shrink-0 text-emerald-300" aria-hidden="true" />
            <p>
              This page only displays fields explicitly returned by the system endpoints. Secrets, credentials, and private configuration values are not exposed.
            </p>
          </div>
        </div>
      )}
    </>
  );
}

function StatusPanel({
  icon: Icon,
  title,
  value,
  detail
}: {
  icon: typeof Server;
  title: string;
  value: React.ReactNode;
  detail: string;
}) {
  return (
    <article className="rounded-xl border border-line bg-panel/80 p-4">
      <div className="flex items-center gap-2 text-[11px] font-medium text-slate-400">
        <Icon size={15} className="text-indigo-300" aria-hidden="true" />
        {title}
      </div>
      <div className="mt-3">{value}</div>
      <p className="mt-2 text-[10px] text-slate-600">{detail}</p>
    </article>
  );
}

function SettingRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 px-4 py-3.5 sm:odd:border-r sm:odd:border-line">
      <dt className="text-[11px] text-slate-500">{label}</dt>
      <dd className="truncate text-xs text-slate-300">{value}</dd>
    </div>
  );
}

function UnavailableSetting({ label }: { label: string }) {
  return (
    <div className="rounded-lg border border-line bg-white/[0.02] p-3.5">
      <p className="text-[10px] text-slate-500">{label}</p>
      <p className="mt-1.5 text-xs font-medium text-slate-400">Not exposed by API</p>
    </div>
  );
}
