import { Plus, Trash2 } from "lucide-react";

import type { ModelSelection } from "../../types/advanced";
import { useOllamaModels } from "../../hooks/useOllamaModels";

const fieldClass =
  "w-full rounded-lg border border-line bg-ink/70 px-3 py-2.5 text-xs text-slate-200 outline-none placeholder:text-slate-600 focus:border-indigo-400/50";

interface ModelSelectionEditorProps {
  models: ModelSelection[];
  onChange: (models: ModelSelection[]) => void;
}

export default function ModelSelectionEditor({
  models,
  onChange
}: ModelSelectionEditorProps) {
  const {
    models: ollamaModels,
    loading: modelsLoading,
    error: modelsError
  } = useOllamaModels();
  const update = (index: number, changes: Partial<ModelSelection>) => {
    onChange(models.map((model, position) =>
      position === index ? { ...model, ...changes } : model
    ));
  };

  return (
    <fieldset>
      <div className="mb-2 flex items-center justify-between gap-3">
        <legend className="text-[11px] font-medium text-slate-300">Models to compare</legend>
        <button
          type="button"
          disabled={models.length >= 10}
          onClick={() => onChange([...models, { provider: "ollama", model_name: "" }])}
          className="inline-flex items-center gap-1 text-[10px] text-indigo-300 hover:text-indigo-200 disabled:opacity-40"
        >
          <Plus size={13} aria-hidden="true" /> Add model
        </button>
      </div>
      <div className="space-y-2">
        {models.map((model, index) => (
          <div key={index} className="grid gap-2 sm:grid-cols-[150px_minmax(0,1fr)_36px]">
            <label className="sr-only" htmlFor={`model-provider-${index}`}>Model {index + 1} provider</label>
            <select
              id={`model-provider-${index}`}
              value={model.provider}
              onChange={(event) => update(index, { provider: event.target.value as ModelSelection["provider"] })}
              className={fieldClass}
            >
              <option value="ollama">Ollama</option>
              <option value="gemini">Google Gemini</option>
            </select>
            <label className="sr-only" htmlFor={`model-name-${index}`}>Model {index + 1} identifier</label>
            <input
              id={`model-name-${index}`}
              list={model.provider === "ollama" ? "ollama-model-options" : undefined}
              value={model.model_name}
              onChange={(event) => update(index, { model_name: event.target.value })}
              placeholder="Provider model identifier"
              required
              maxLength={255}
              className={fieldClass}
            />
            <button
              type="button"
              aria-label={`Remove model ${index + 1}`}
              disabled={models.length <= 2}
              onClick={() => onChange(models.filter((_, position) => position !== index))}
              className="inline-flex min-h-9 items-center justify-center rounded-lg border border-line text-slate-500 hover:text-rose-300 disabled:opacity-30"
            >
              <Trash2 size={14} aria-hidden="true" />
            </button>
          </div>
        ))}
      </div>
      <datalist id="ollama-model-options">
        {ollamaModels.map((model) => (
          <option key={model.name} value={model.name}>
            {model.available ? "Available in Ollama" : "Configured, not currently available"}
          </option>
        ))}
      </datalist>
      {modelsError ? (
        <p role="status" className="mt-2 text-[10px] text-amber-200">
          Ollama discovery is unavailable. Enter model identifiers manually.
        </p>
      ) : modelsLoading ? (
        <p role="status" className="mt-2 text-[10px] text-slate-500">
          Discovering Ollama models…
        </p>
      ) : (
        <p role="status" className="mt-2 text-[10px] text-slate-500">
          {ollamaModels.filter((model) => model.available).length} Ollama models available; model names remain editable.
        </p>
      )}
      <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
        Use model identifiers available to the selected provider. The run verifies each model and reports unavailable models as failures.
      </p>
    </fieldset>
  );
}
