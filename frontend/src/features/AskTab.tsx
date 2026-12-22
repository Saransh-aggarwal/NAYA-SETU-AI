import { useState } from "react";
import { api, newId } from "../api";
import { TOPIC_TO_TEMPLATE, type CaseState, type Chat } from "../types";

type Props = {
  chats: Chat[];
  onChatsChange: (next: Chat[]) => void;
  caseState: CaseState | null;
  onCaseStateChange: (next: CaseState | null) => void;
  hosted: boolean;
  provider: string | null;
  consent: boolean;
  onConsentChange: (v: boolean) => void;
  run: (fn: () => Promise<void>) => Promise<void>;
  onStartDraft: (templateId: string, question: string) => void;
  say: (m: string) => void;
};

const SAMPLES = [
  "An online seller refused a refund for a defective phone I bought for personal use. What rules apply?",
  "My employer in Delhi has withheld two months of salary. How can I claim it?",
  "My central RTI request received no reply after 40 days. Can I appeal?",
  "The police refused to register my FIR. What can I do next?",
  "My cheque bounced. When should I send a demand notice?",
  "Who can attest my affidavit?",
  "Who qualifies for free legal aid?",
];

export function AskTab({
  chats,
  onChatsChange,
  caseState,
  onCaseStateChange,
  hosted,
  provider,
  consent,
  onConsentChange,
  run,
  onStartDraft,
  say,
}: Props) {
  const [question, setQuestion] = useState("");
  const [downvoteId, setDownvoteId] = useState<string | null>(null);

  const permission = !provider ? (
    <p>Local mode · No external AI configured</p>
  ) : (
    <label className="check">
      <input
        type="checkbox"
        checked={consent}
        onChange={(e) => onConsentChange(e.target.checked)}
      />{" "}
      Allow sending fictional questions to {provider}
    </label>
  );

  async function sendQuestion(text: string) {
    const r = await api("chat", {
      question: text,
      consent,
      previous: hosted ? chats.at(-1)?.question : undefined,
      case_state: caseState || undefined,
    });
    const entry: Chat = { id: newId(), question: text, ...r };
    const updated = [...chats, entry].slice(-20);
    onChatsChange(updated);
    if (r.case_state) {
      onCaseStateChange(r.case_state);
      if (hosted)
        sessionStorage.setItem("nyaya-case-state", JSON.stringify(r.case_state));
    }
    if (hosted) sessionStorage.setItem("nyaya-history", JSON.stringify(updated));
    setQuestion("");
  }

  async function submitVote(
    item: Chat,
    rating: "up" | "down",
    reason: string,
  ) {
    await api("feedback", {
      question: item.question,
      rating,
      topic: item.topic ?? null,
      mode: item.mode,
      reason,
    });
    const updated = chats.map((c) =>
      c.id === item.id ? { ...c, vote: rating } : c,
    );
    onChatsChange(updated);
    if (hosted) sessionStorage.setItem("nyaya-history", JSON.stringify(updated));
    setDownvoteId(null);
    say(
      rating === "up"
        ? "Thanks — recorded for offline evaluation."
        : "Feedback recorded for offline review.",
    );
  }

  const hasContext =
    caseState &&
    (caseState.topic ||
      caseState.state ||
      (caseState.dates && caseState.dates.length > 0) ||
      caseState.status);

  return (
    <div className="layout">
      <section>
        <h2>Understand your options</h2>
        <p>
          Describe one fictional dispute. Include the state, key dates and what
          outcome you want. Leave out names and account numbers.
        </p>
        {hasContext && (
          <div className="contextBar" aria-label="Active case context">
            <small>Active context</small>
            <div className="pillRow">
              {caseState.topic && <span className="pill">{caseState.topic}</span>}
              {caseState.state && <span className="pill">{caseState.state}</span>}
              {caseState.status && (
                <span className="pill">{caseState.status.replace(/_/g, " ")}</span>
              )}
              {caseState.dates?.slice(0, 2).map((d) => (
                <span className="pill" key={d}>
                  {d}
                </span>
              ))}
            </div>
            <button
              type="button"
              className="linkBtn"
              onClick={() => {
                onCaseStateChange(null);
                sessionStorage.removeItem("nyaya-case-state");
                say("Active case context cleared.");
              }}
            >
              Clear context
            </button>
          </div>
        )}
        <details>
          <summary>Try a sample question</summary>
          {SAMPLES.map((q) => (
            <button
              key={q}
              type="button"
              className="sample"
              onClick={() => setQuestion(q)}
            >
              {q}
            </button>
          ))}
        </details>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void run(() => sendQuestion(question));
          }}
        >
          <label>
            Your question
            <textarea
              required
              maxLength={1500}
              placeholder="How can I contact the NALSA helpline?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </label>
          {permission}
          <p className="hint">
            Section references come from a limited Indian law library. Optional
            AI can explain your facts. Verify local rules and deadlines with an
            advocate.
          </p>
          <button>Ask a question →</button>
        </form>
      </section>
      <div>
        {[...chats].reverse().map((c) => (
          <section key={c.id}>
            <small>{c.mode}</small>
            <h2>{c.issue || c.question}</h2>
            {c.issue && <p className="question">{c.question}</p>}
            {c.context && <p>{c.context}</p>}
            {c.candidates && c.candidates.length > 0 && (
              <div className="pillRow" style={{ marginBottom: 14 }}>
                {c.candidates.map((cand) => (
                  <button
                    key={cand.topic}
                    type="button"
                    className="sample"
                    onClick={() =>
                      void run(() => sendQuestion(`${cand.title}: ${c.question}`))
                    }
                  >
                    Examine {cand.title} →
                  </button>
                ))}
              </div>
            )}
            {c.sections ? (
              c.sections.map((part) => (
                <div key={part.heading} className="analysis">
                  <h3>{part.heading}</h3>
                  {part.heading === "Relevant provisions" ? (
                    c.sources.map((source, n) => (
                      <div className="authority" key={source.title}>
                        <a href={source.url} target="_blank" rel="noreferrer">
                          [{n + 1}] {source.title} ↗
                        </a>
                        <p>{source.text}</p>
                      </div>
                    ))
                  ) : (
                    <p>{part.text}</p>
                  )}
                </div>
              ))
            ) : (
              <>
                <pre>{c.answer}</pre>
                {c.sources.map((s) => (
                  <p key={s.title}>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.title} ↗
                    </a>
                  </p>
                ))}
              </>
            )}
            {c.topic && TOPIC_TO_TEMPLATE[c.topic] && (
              <div style={{ marginTop: 14 }}>
                <button
                  type="button"
                  className="sample"
                  onClick={() =>
                    onStartDraft(TOPIC_TO_TEMPLATE[c.topic!], c.question)
                  }
                >
                  Draft matching document →
                </button>
              </div>
            )}
            <div className="voteRow">
              <small>Was this helpful?</small>
              <button
                type="button"
                className={c.vote === "up" ? "voteBtn active" : "voteBtn"}
                disabled={!!c.vote}
                aria-label="Helpful"
                onClick={() => void run(() => submitVote(c, "up", "helpful"))}
              >
                👍 Helpful
              </button>
              <button
                type="button"
                className={c.vote === "down" ? "voteBtn active" : "voteBtn"}
                disabled={!!c.vote}
                aria-label="Needs improvement"
                onClick={() =>
                  setDownvoteId(downvoteId === c.id ? null : c.id)
                }
              >
                👎 Needs work
              </button>
            </div>
            {downvoteId === c.id && !c.vote && (
              <div className="pillRow" style={{ marginTop: 8 }}>
                {[
                  ["wrong_topic", "Wrong topic"],
                  ["missing_state_rule", "Missing state rule"],
                  ["broken_link", "Broken link"],
                  ["unclear_wording", "Unclear wording"],
                ].map(([code, label]) => (
                  <button
                    key={code}
                    type="button"
                    className="voteBtn"
                    onClick={() => void run(() => submitVote(c, "down", code))}
                  >
                    {label}
                  </button>
                ))}
              </div>
            )}
            {c.sections && (
              <p className="hint" style={{ marginTop: 12 }}>
                Educational information only. A qualified advocate should check
                how the law applies to your circumstances.
              </p>
            )}
          </section>
        ))}
      </div>
    </div>
  );
}
