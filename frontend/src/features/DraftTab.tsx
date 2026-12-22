import { useState } from "react";
import { Salary } from "../Salary";
import { api, downloadBlob } from "../api";
import { Reference } from "../components/Reference";
import type { Spec } from "../types";

type Props = {
  specs: Record<string, Spec>;
  id: string;
  onSelect: (nextId: string) => void;
  fields: Record<string, string>;
  onFieldsChange: (next: Record<string, string>) => void;
  provider: string | null;
  consent: boolean;
  onConsentChange: (v: boolean) => void;
  busy: boolean;
  run: (fn: () => Promise<void>) => Promise<void>;
  say: (m: string) => void;
};

export function DraftTab({
  specs,
  id,
  onSelect,
  fields,
  onFieldsChange,
  provider,
  consent,
  onConsentChange,
  busy,
  run,
  say,
}: Props) {
  const [notes, setNotes] = useState("");
  const [preview, setPreview] = useState("");
  const [suggestion, setSuggestion] = useState("");
  const [approved, setApproved] = useState(false);
  const [previewEdited, setPreviewEdited] = useState(false);
  const [wordStatus, setWordStatus] = useState("");

  const spec = specs[id];
  if (!spec) return null;

  function invalidate() {
    setPreview("");
    setApproved(false);
    setPreviewEdited(false);
    setSuggestion("");
    setWordStatus("");
  }

  function updateField(k: string, v: string) {
    onFieldsChange({ ...fields, [k]: v });
    invalidate();
  }

  const remaining = spec.fields.filter((k) => !fields[k]?.trim());

  const permission = !provider ? (
    <p>Local mode · No external AI configured</p>
  ) : (
    <label className="check">
      <input
        type="checkbox"
        checked={consent}
        onChange={(e) => onConsentChange(e.target.checked)}
      />{" "}
      Allow sending fictional notes to {provider}
    </label>
  );

  return (
    <div className="layout">
      <div>
        <section>
          <label>
            Document type
            <select
              value={id}
              onChange={(e) => {
                onSelect(e.target.value);
                onFieldsChange({});
                onConsentChange(false);
                invalidate();
                setNotes("");
                say("");
              }}
            >
              {Object.entries(specs).map(([k, s]) => (
                <option key={k} value={k}>
                  {s.title}
                </option>
              ))}
            </select>
          </label>
          <details>
            <summary>Collect details from notes</summary>
            <textarea
              placeholder="Paste fictional notes"
              maxLength={4000}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
            />
            {permission}
            <button
              type="button"
              onClick={() =>
                run(async () => {
                  const r = await api("documents/intake", {
                    type_id: id,
                    notes,
                    consent,
                  });
                  const merged = {
                    ...r.fields,
                    ...Object.fromEntries(
                      Object.entries(fields).filter(([, v]) => v.trim()),
                    ),
                  };
                  onFieldsChange(merged);
                  invalidate();
                  const missing = spec.fields.filter((k) => !merged[k]?.trim());
                  say(
                    (r.mode === "guided"
                      ? "Manual intake. "
                      : "Review the extracted values. ") +
                      (missing.length
                        ? "Please provide " + missing.join(", ")
                        : "All fields filled."),
                  );
                })
              }
            >
              Suggest fields
            </button>
          </details>
          <div className="progressLine">
            <small>Required details</small>
            <span>
              {spec.fields.length - remaining.length} / {spec.fields.length}
            </span>
          </div>
          <progress
            max={spec.fields.length}
            value={spec.fields.length - remaining.length}
          />
          <p>
            {remaining.length
              ? "Next: " + remaining[0]
              : "All required fields complete."}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void run(async () => {
                setApproved(false);
                setPreviewEdited(false);
                setPreview(
                  (
                    await api("documents/generate", {
                      type_id: id,
                      fields,
                    })
                  ).text,
                );
                setTimeout(
                  () =>
                    document
                      .getElementById("preview")
                      ?.scrollIntoView({ block: "nearest" }),
                  0,
                );
              });
            }}
          >
            {spec.fields.map((k, i) => {
              const props = {
                required: true,
                maxLength: 4000,
                value: fields[k] || "",
                onChange: (
                  e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>,
                ) => {
                  onFieldsChange({ ...fields, [k]: e.target.value });
                  invalidate();
                },
              };
              return (
                <div key={k}>
                  {id === "salary_notice" && k === "Amount outstanding" && (
                    <Salary
                      apply={(total, breakdown) => {
                        onFieldsChange({
                          ...fields,
                          "Amount outstanding": total,
                          "Month-wise salary breakdown": breakdown,
                        });
                        invalidate();
                      }}
                    />
                  )}
                  <label>
                    {k}
                    {i < 3 ? <input {...props} /> : <textarea {...props} />}
                  </label>
                  {k === spec.narrative && (
                    <>
                      {["affidavit", "rti_application"].includes(id) && (
                        <p>
                          Enter one item per line. Numbering is added
                          automatically.
                        </p>
                      )}
                      {provider && (
                        <details className="wording">
                          <summary>Improve wording with {provider}</summary>
                          <p>
                            Send only the fictional “{k}” passage and public
                            context for one suggestion. This uses your{" "}
                            {provider} quota. Check every fact before accepting.
                          </p>
                          <button
                            type="button"
                            disabled={!fields[k]?.trim()}
                            onClick={() =>
                              run(async () => {
                                setSuggestion("");
                                setWordStatus("");
                                try {
                                  const r = await api("documents/wording", {
                                    type_id: id,
                                    text: fields[k],
                                    consent: true,
                                  });
                                  setSuggestion(r.suggestion);
                                } catch (e) {
                                  setWordStatus(String(e));
                                }
                              })
                            }
                          >
                            Send passage to {provider}
                          </button>
                          {wordStatus && <p role="alert">{wordStatus}</p>}
                          {suggestion && (
                            <>
                              <h3>Proposed wording</h3>
                              <pre>{suggestion}</pre>
                              <div className="flex flex-wrap gap-2">
                                <button
                                  type="button"
                                  onClick={() => updateField(k, suggestion)}
                                >
                                  Accept wording
                                </button>
                                <button
                                  type="button"
                                  onClick={() => setSuggestion("")}
                                >
                                  Keep original
                                </button>
                              </div>
                            </>
                          )}
                        </details>
                      )}
                    </>
                  )}
                </div>
              );
            })}
            <details>
              <summary>Supporting details and enclosures · optional</summary>
              {spec.optional.map((k) => (
                <label key={k}>
                  {k}
                  <textarea
                    maxLength={4000}
                    placeholder={
                      k === "Enclosures"
                        ? "One document title per line"
                        : undefined
                    }
                    value={fields[k] || ""}
                    onChange={(e) => updateField(k, e.target.value)}
                  />
                </label>
              ))}
            </details>
            <button>Prepare preview →</button>
          </form>
        </section>
      </div>
      <div>
        <section id="preview" className="paper">
          <small>DRAFT &nbsp; / &nbsp; EDITABLE PREVIEW</small>
          <h2>{spec.title}</h2>
          {preview ? (
            <>
              <textarea
                className="long"
                aria-label="Draft preview"
                value={preview}
                onChange={(e) => {
                  setPreview(e.target.value);
                  setPreviewEdited(true);
                  setApproved(false);
                }}
              />
              {previewEdited && (
                <p className="hint">
                  You edited the preview directly. Keep the title and signature
                  line intact before exporting.
                </p>
              )}
              <label className="check">
                <input
                  type="checkbox"
                  checked={approved}
                  onChange={(e) => setApproved(e.target.checked)}
                />
                I reviewed the facts and wording for this draft.
              </label>
              <div className="flex flex-wrap gap-3">
                {["docx", "pdf"].map((format) => (
                  <button
                    key={format}
                    disabled={busy || !approved}
                    onClick={() =>
                      run(async () => {
                        const output = await api("documents/generate", {
                          type_id: id,
                          fields,
                          preview,
                          format,
                          allow_preview_edits: previewEdited,
                        });
                        const blob =
                          output instanceof Blob
                            ? output
                            : await api("documents/" + output.id + "/download");
                        downloadBlob(blob, `${id}-draft.${format}`);
                        say(
                          "Draft exported. Review it with an advocate before use.",
                        );
                      })
                    }
                  >
                    Download {format.toUpperCase()} ↓
                  </button>
                ))}
              </div>
              <p>Use DOCX for best fidelity. PDF prints ₹ as INR.</p>
            </>
          ) : (
            <p>
              Complete the required fields and select Prepare preview. You can
              then edit the wording and export a draft.
            </p>
          )}
        </section>
        <aside>
          <small>Before you sign or submit</small>
          <p>{spec.check}</p>
          {spec.link && (
            <a href={spec.link[1]} target="_blank" rel="noreferrer">
              {spec.link[0]} ↗
            </a>
          )}
        </aside>
        <Reference item={spec.source} />
      </div>
    </div>
  );
}
