import { useState } from "react";
import { api, downloadBlob } from "../api";
import { Reference } from "../components/Reference";
import type { Review, Spec } from "../types";

type Props = {
  specs: Record<string, Spec>;
  hosted: boolean;
  busy: boolean;
  run: (fn: () => Promise<void>) => Promise<void>;
  say: (m: string) => void;
};

export function ReviewTab({ specs, hosted, busy, run, say }: Props) {
  // Independent state so switching document type in Review never wipes Draft fields.
  const [reviewTypeId, setReviewTypeId] = useState("legal_notice");
  const [review, setReview] = useState<Review>();
  const [copy, setCopy] = useState("");
  const [ok, setOk] = useState(false);

  const spec = specs[reviewTypeId];
  const maxBytes = hosted ? 4_000_000 : 5 * 1024 * 1024;

  return (
    <div className="layout">
      <section>
        <h2>Check a PDF or DOCX</h2>
        <p>
          Use one of the six supported drafts. Up to {hosted ? 4 : 5} MB. Text
          only, without scans or passwords. Export creates a new copy with
          simplified formatting.
        </p>
        <label>
          Document type
          <select
            value={reviewTypeId}
            onChange={(e) => {
              setReviewTypeId(e.target.value);
              setReview(undefined);
              setOk(false);
              setCopy("");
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
        {spec && <Reference item={spec.source} />}
        <label>
          Choose document
          <input
            key={reviewTypeId}
            type="file"
            accept=".docx,.pdf"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (!f) return;
              if (f.size > maxBytes) {
                setReview(undefined);
                say(`Choose a file up to ${hosted ? 4 : 5} MB.`);
                return;
              }
              const data = new FormData();
              data.set("file", f);
              setReview(undefined);
              setOk(false);
              void run(async () => {
                const result = await api(
                  "analysis?type_id=" + reviewTypeId,
                  data,
                );
                setReview(result);
                setCopy(result.suggestion);
              });
            }}
          />
        </label>
        {review && (
          <>
            <small>{review.words} WORDS · ORIGINAL TEXT</small>
            <pre>{review.text}</pre>
          </>
        )}
      </section>
      <section>
        <h2>Suggested corrections</h2>
        <p>
          Checks for repeated words, extra spaces, missing dates, signature
          cues, placeholders and document-type cues.
        </p>
        {review && (
          <>
            {review.issues.map((i) => (
              <p key={i}>• {i}</p>
            ))}
            <textarea
              aria-label="Corrected text"
              className="long"
              value={copy}
              onChange={(e) => {
                setCopy(e.target.value);
                setOk(false);
              }}
            />
            <label className="check">
              <input
                type="checkbox"
                checked={ok}
                onChange={(e) => setOk(e.target.checked)}
              />{" "}
              I have reviewed and approve these changes.
            </label>
            <div className="flex flex-wrap gap-3">
              {["docx", "pdf"].map((format) => (
                <button
                  key={format}
                  disabled={busy || !ok}
                  onClick={() =>
                    run(async () => {
                      const output = await api("corrections", {
                        original_id: review.original_id,
                        text: copy,
                        confirm: ok,
                        format,
                        type_id: reviewTypeId,
                      });
                      const blob =
                        output instanceof Blob
                          ? output
                          : await api("documents/" + output.id + "/download");
                      downloadBlob(blob, `corrected-draft.${format}`);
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
          </>
        )}
      </section>
    </div>
  );
}
