import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { Database, FileJson2, FilePlus2, Pencil, Plus, Trash2, Upload } from "lucide-react";

import EmptyState from "../components/EmptyState";
import PageHeader from "../components/PageHeader";
import Button from "../components/ui/Button";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import ErrorState from "../components/ui/ErrorState";
import LoadingState from "../components/ui/LoadingState";
import Modal from "../components/ui/Modal";
import Panel from "../components/ui/Panel";
import { useAsyncResource } from "../hooks/useAsyncResource";
import { useToast } from "../hooks/useToast";
import { datasetsApi, type DatasetRequest } from "../services/datasets";
import type { EvaluationDataset, EvaluationSample } from "../types/api";
import { formatDate } from "../utils/format";

export default function DatasetsPage() {
  const { notify } = useToast();
  const importInput = useRef<HTMLInputElement>(null);
  const loadDatasets = useCallback(() => datasetsApi.listAll(), []);
  const {
    data: datasets,
    loading: datasetsLoading,
    error: datasetsError,
    refresh: refreshDatasets
  } = useAsyncResource(loadDatasets);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const loadSamples = useCallback(
    () => (selectedId ? datasetsApi.samplesAll(selectedId) : Promise.resolve([])),
    [selectedId]
  );
  const {
    data: samples,
    loading: samplesLoading,
    error: samplesError,
    refresh: refreshSamples
  } = useAsyncResource(loadSamples);
  const [datasetFormOpen, setDatasetFormOpen] = useState(false);
  const [datasetEdit, setDatasetEdit] = useState<EvaluationDataset | null>(null);
  const [datasetName, setDatasetName] = useState("");
  const [datasetDescription, setDatasetDescription] = useState("");
  const [savingDataset, setSavingDataset] = useState(false);
  const [datasetToDelete, setDatasetToDelete] = useState<EvaluationDataset | null>(null);
  const [deletingDataset, setDeletingDataset] = useState(false);
  const [sampleFormOpen, setSampleFormOpen] = useState(false);
  const [sampleEdit, setSampleEdit] = useState<EvaluationSample | null>(null);
  const [sampleQuestion, setSampleQuestion] = useState("");
  const [sampleReference, setSampleReference] = useState("");
  const [sampleContexts, setSampleContexts] = useState("");
  const [savingSample, setSavingSample] = useState(false);
  const [sampleToDelete, setSampleToDelete] = useState<EvaluationSample | null>(null);
  const [deletingSample, setDeletingSample] = useState(false);
  const [importing, setImporting] = useState(false);

  const selectedDataset = datasets?.find((dataset) => dataset.id === selectedId) ?? null;

  useEffect(() => {
    if (!selectedId && datasets?.length) setSelectedId(datasets[0].id);
    if (selectedId && datasets && !datasets.some((dataset) => dataset.id === selectedId)) {
      setSelectedId(datasets[0]?.id ?? null);
    }
  }, [datasets, selectedId]);

  const openDatasetForm = (dataset: EvaluationDataset | null) => {
    setDatasetEdit(dataset);
    setDatasetName(dataset?.name ?? "");
    setDatasetDescription(dataset?.description ?? "");
    setDatasetFormOpen(true);
  };

  const saveDataset = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const request: DatasetRequest = {
      name: datasetName.trim(),
      description: datasetDescription.trim() || null
    };
    setSavingDataset(true);
    try {
      const result = datasetEdit
        ? await datasetsApi.update(datasetEdit.id, request)
        : await datasetsApi.create(request);
      notify("success", datasetEdit ? "Dataset updated." : "Dataset created.");
      setDatasetFormOpen(false);
      setSelectedId(result.id);
      refreshDatasets();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Dataset could not be saved.");
    } finally {
      setSavingDataset(false);
    }
  };

  const removeDataset = async () => {
    if (!datasetToDelete) return;
    setDeletingDataset(true);
    try {
      await datasetsApi.remove(datasetToDelete.id);
      notify("success", "Dataset deleted.");
      setDatasetToDelete(null);
      refreshDatasets();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Dataset could not be deleted.");
    } finally {
      setDeletingDataset(false);
    }
  };

  const openSampleForm = (sample: EvaluationSample | null) => {
    setSampleEdit(sample);
    setSampleQuestion(sample?.question ?? "");
    setSampleReference(sample?.ground_truth ?? "");
    setSampleContexts(sample?.expected_context?.join("\n") ?? "");
    setSampleFormOpen(true);
  };

  const saveSample = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selectedId) return;
    const contexts = sampleContexts
      .split(/\r?\n/)
      .map((context) => context.trim())
      .filter(Boolean);
    const request = {
      question: sampleQuestion.trim(),
      ground_truth: sampleReference.trim() || null,
      expected_context: contexts.length ? contexts : null
    };
    setSavingSample(true);
    try {
      if (sampleEdit) {
        await datasetsApi.updateSample(selectedId, sampleEdit.id, request);
      } else {
        await datasetsApi.addSample(selectedId, request);
      }
      notify("success", sampleEdit ? "Sample updated." : "Sample added.");
      setSampleFormOpen(false);
      refreshSamples();
      refreshDatasets();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Sample could not be saved.");
    } finally {
      setSavingSample(false);
    }
  };

  const removeSample = async () => {
    if (!selectedId || !sampleToDelete) return;
    setDeletingSample(true);
    try {
      await datasetsApi.removeSample(selectedId, sampleToDelete.id);
      notify("success", "Sample deleted.");
      setSampleToDelete(null);
      refreshSamples();
      refreshDatasets();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Sample could not be deleted.");
    } finally {
      setDeletingSample(false);
    }
  };

  const importFile = async (file: File) => {
    if (!selectedId) return;
    if (!/\.(csv|json)$/i.test(file.name)) {
      notify("error", "Choose a CSV or JSON dataset file.");
      return;
    }
    setImporting(true);
    try {
      const response = await datasetsApi.import(selectedId, file);
      notify("success", `Imported ${response.total} sample${response.total === 1 ? "" : "s"}.`);
      refreshSamples();
      refreshDatasets();
    } catch (reason) {
      notify("error", reason instanceof Error ? reason.message : "Dataset import failed.");
    } finally {
      setImporting(false);
      if (importInput.current) importInput.current.value = "";
    }
  };

  return (
    <>
      <PageHeader
        eyebrow="Evaluation inputs"
        title="Datasets"
        description="Manage question and reference samples used by evaluation runs."
        actions={
          <Button variant="primary" onClick={() => openDatasetForm(null)}>
            <Plus size={14} aria-hidden="true" /> New dataset
          </Button>
        }
      />
      {datasetsError ? (
        <Panel><ErrorState message={datasetsError} onRetry={refreshDatasets} /></Panel>
      ) : datasetsLoading ? (
        <Panel><LoadingState label="Loading datasets..." /></Panel>
      ) : (
        <div className="grid gap-5 xl:grid-cols-[300px_minmax(0,1fr)]">
          <Panel
            title={`Your datasets${datasets ? ` · ${datasets.length}` : ""}`}
            action={
              <Button
                aria-label="Create dataset"
                onClick={() => openDatasetForm(null)}
                className="min-h-8 px-2"
              >
                <Plus size={14} aria-hidden="true" />
              </Button>
            }
          >
            {!datasets?.length ? (
              <EmptyState
                icon={Database}
                title="No datasets yet"
                description="Create a dataset, add reference questions, or import a CSV or JSON file."
                compact
              />
            ) : (
              <ul className="divide-y divide-line/80">
                {datasets.map((dataset) => (
                  <li key={dataset.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedId(dataset.id)}
                      className={`w-full px-4 py-3.5 text-left transition ${
                        selectedId === dataset.id ? "bg-indigo-500/[0.08]" : "hover:bg-white/[0.025]"
                      }`}
                    >
                      <span className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-medium text-slate-200">{dataset.name}</span>
                        <span className="rounded-full bg-white/[0.05] px-2 py-0.5 text-[10px] text-slate-400">
                          {dataset.sample_count}
                        </span>
                      </span>
                      <span className="mt-1 block truncate text-[10px] text-slate-600">
                        {dataset.description || "No description"}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Panel>

          <Panel
            title={selectedDataset?.name ?? "Dataset samples"}
            description={
              selectedDataset
                ? `${selectedDataset.sample_count} samples · updated ${formatDate(selectedDataset.updated_at)}`
                : "Select a dataset to view its samples"
            }
            action={
              selectedDataset && (
                <div className="flex flex-wrap gap-2">
                  <input
                    ref={importInput}
                    type="file"
                    accept=".csv,.json"
                    className="sr-only"
                    aria-label="Import CSV or JSON samples"
                    disabled={importing}
                    onChange={(event) => {
                      const file = event.target.files?.[0];
                      if (file) void importFile(file);
                    }}
                  />
                  <Button
                    onClick={() => importInput.current?.click()}
                    loading={importing}
                    className="px-2.5"
                  >
                    <Upload size={13} aria-hidden="true" /> Import
                  </Button>
                  <Button
                    aria-label="Edit dataset"
                    onClick={() => openDatasetForm(selectedDataset)}
                    className="px-2.5"
                  >
                    <Pencil size={13} aria-hidden="true" />
                  </Button>
                  <Button
                    variant="ghost"
                    aria-label="Delete dataset"
                    onClick={() => setDatasetToDelete(selectedDataset)}
                    className="px-2.5 text-rose-300"
                  >
                    <Trash2 size={13} aria-hidden="true" />
                  </Button>
                  <Button variant="primary" onClick={() => openSampleForm(null)}>
                    <Plus size={13} aria-hidden="true" /> Add sample
                  </Button>
                </div>
              )
            }
          >
            {!selectedDataset ? (
              <EmptyState
                icon={FilePlus2}
                title="Choose or create a dataset"
                description="Dataset samples are stored by the backend and can be imported from CSV or JSON."
                compact
              />
            ) : samplesLoading ? (
              <LoadingState label="Loading samples..." />
            ) : samplesError ? (
              <ErrorState message={samplesError} onRetry={refreshSamples} />
            ) : !samples?.length ? (
              <EmptyState
                icon={FileJson2}
                title="This dataset has no samples"
                description="Add a question and optional ground-truth answer, or import a sample file."
                compact
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left">
                  <thead className="bg-white/[0.015] text-[10px] uppercase tracking-wider text-slate-600">
                    <tr>
                      <th className="w-[35%] px-4 py-3 font-medium">Question</th>
                      <th className="w-[35%] px-4 py-3 font-medium">Reference answer</th>
                      <th className="px-4 py-3 font-medium">Expected contexts</th>
                      <th className="px-4 py-3 text-right font-medium">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line/80">
                    {samples.map((sample) => (
                      <tr key={sample.id} className="align-top hover:bg-white/[0.015]">
                        <td className="px-4 py-3.5 text-xs leading-relaxed text-slate-300">
                          <p className="line-clamp-4">{sample.question}</p>
                        </td>
                        <td className="px-4 py-3.5 text-xs leading-relaxed text-slate-400">
                          {sample.ground_truth ? (
                            <p className="line-clamp-4">{sample.ground_truth}</p>
                          ) : (
                            <span className="text-slate-600">Not provided</span>
                          )}
                        </td>
                        <td className="px-4 py-3.5 text-xs text-slate-500">
                          {sample.expected_context?.length ?? 0}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="flex justify-end gap-1">
                            <Button
                              aria-label="Edit sample"
                              onClick={() => openSampleForm(sample)}
                              className="min-h-8 px-2 py-1.5"
                            >
                              <Pencil size={13} aria-hidden="true" />
                            </Button>
                            <Button
                              variant="ghost"
                              aria-label="Delete sample"
                              onClick={() => setSampleToDelete(sample)}
                              className="min-h-8 px-2 py-1.5 text-rose-300"
                            >
                              <Trash2 size={13} aria-hidden="true" />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>
        </div>
      )}

      {datasetFormOpen && (
        <Modal
          title={datasetEdit ? "Edit dataset" : "Create dataset"}
          onClose={() => setDatasetFormOpen(false)}
        >
          <form onSubmit={(event) => void saveDataset(event)} className="space-y-4">
            <FormField label="Dataset name" required>
              <input
                value={datasetName}
                onChange={(event) => setDatasetName(event.target.value)}
                required
                maxLength={255}
                className={inputClass}
              />
            </FormField>
            <FormField label="Description">
              <textarea
                value={datasetDescription}
                onChange={(event) => setDatasetDescription(event.target.value)}
                rows={3}
                maxLength={4000}
                className={inputClass}
              />
            </FormField>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" onClick={() => setDatasetFormOpen(false)}>Cancel</Button>
              <Button type="submit" variant="primary" loading={savingDataset}>
                {datasetEdit ? "Save changes" : "Create dataset"}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {sampleFormOpen && (
        <Modal
          title={sampleEdit ? "Edit evaluation sample" : "Add evaluation sample"}
          onClose={() => setSampleFormOpen(false)}
          size="max-w-2xl"
        >
          <form onSubmit={(event) => void saveSample(event)} className="space-y-4">
            <FormField label="Question" required>
              <textarea
                value={sampleQuestion}
                onChange={(event) => setSampleQuestion(event.target.value)}
                required
                maxLength={12000}
                rows={3}
                className={inputClass}
              />
            </FormField>
            <FormField label="Ground-truth answer" hint="Optional. Needed for context precision and recall.">
              <textarea
                value={sampleReference}
                onChange={(event) => setSampleReference(event.target.value)}
                maxLength={50000}
                rows={3}
                className={inputClass}
              />
            </FormField>
            <FormField label="Expected contexts" hint="Optional. Enter one context per line.">
              <textarea
                value={sampleContexts}
                onChange={(event) => setSampleContexts(event.target.value)}
                rows={3}
                className={inputClass}
              />
            </FormField>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" onClick={() => setSampleFormOpen(false)}>Cancel</Button>
              <Button type="submit" variant="primary" loading={savingSample}>
                {sampleEdit ? "Save sample" : "Add sample"}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {datasetToDelete && (
        <ConfirmDialog
          title="Delete dataset?"
          description={`Delete “${datasetToDelete.name}” and its samples? Datasets with evaluation runs may be protected by the backend.`}
          onCancel={() => setDatasetToDelete(null)}
          onConfirm={() => void removeDataset()}
          loading={deletingDataset}
        />
      )}
      {sampleToDelete && (
        <ConfirmDialog
          title="Delete sample?"
          description="This sample will be removed from the dataset and cannot be restored."
          onCancel={() => setSampleToDelete(null)}
          onConfirm={() => void removeSample()}
          loading={deletingSample}
        />
      )}
    </>
  );
}

const inputClass =
  "mt-1.5 w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs leading-relaxed text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";

function FormField({
  label,
  required = false,
  hint,
  children
}: {
  label: string;
  required?: boolean;
  hint?: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-xs font-medium text-slate-300">
      {label}{required ? " *" : ""}
      {hint && <span className="ml-2 font-normal text-slate-600">{hint}</span>}
      {children}
    </label>
  );
}
