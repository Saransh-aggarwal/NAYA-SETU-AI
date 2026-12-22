import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, newId, readSessionJson } from "./api";
import { AskTab } from "./features/AskTab";
import { DraftTab } from "./features/DraftTab";
import { ReviewTab } from "./features/ReviewTab";
import "./style.css";
import type { CaseState, Chat, Spec } from "./types";

function App() {
  const [tab, setTab] = useState(0);
  const [specs, setSpecs] = useState<Record<string, Spec>>({});
  const [draftId, setDraftId] = useState("legal_notice");
  const [fields, setFields] = useState<Record<string, string>>({});
  const [chats, setChats] = useState<Chat[]>([]);
  const [caseState, setCaseState] = useState<CaseState | null>(null);
  const [consent, setConsent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [hosted, setHosted] = useState(false);
  const [provider, setProvider] = useState<string | null>(null);

  function refreshProvider() {
    api("provider")
      .then(({ provider: next }) => {
        if (next !== provider) {
          setConsent(false);
          setProvider(next);
        }
      })
      .catch(() => {
        // Keep current state on transient network hiccups.
      });
  }

  useEffect(() => {
    window.addEventListener("focus", refreshProvider);
    return () => window.removeEventListener("focus", refreshProvider);
  }, [provider]);

  async function run(fn: () => Promise<void>) {
    setBusy(true);
    setMsg("");
    try {
      await fn();
    } catch (e) {
      setMsg(String(e));
    } finally {
      setBusy(false);
    }
  }

  useEffect(() => {
    void run(async () => {
      setSpecs(await api("documents/types"));
      const info = await api("provider");
      setProvider(info.provider);
      setHosted(!!info.hosted);
      if (info.hosted) {
        const stored = readSessionJson<Chat[]>("nyaya-history", []);
        setChats(
          Array.isArray(stored)
            ? stored.map((c) => (c.id ? c : { ...c, id: newId() }))
            : [],
        );
        setCaseState(readSessionJson<CaseState | null>("nyaya-case-state", null));
      } else {
        const loaded = (await api("chat")) as Omit<Chat, "id">[];
        setChats(loaded.map((c) => ({ ...c, id: newId() })));
        const lastState = [...loaded]
          .reverse()
          .find((c) => (c as Chat).case_state)?.case_state;
        if (lastState) setCaseState(lastState);
      }
    });
  }, []);

  function startDraftFromAsk(templateId: string, question: string) {
    const spec = specs[templateId];
    if (!spec) return;
    setDraftId(templateId);
    setFields({ [spec.narrative]: question });
    setConsent(false);
    setTab(0);
    setMsg("Pre-filled draft narrative from your question. Review every field.");
  }

  return (
    <>
      <header>
        <div className="wrap flex items-center justify-between gap-5 flex-wrap">
          <strong>
            <span>§</span> NyayaSetu <em>AI</em>
          </strong>
          <nav>
            {["Draft", "Review", "Ask"].map((v, i) => (
              <button
                key={v}
                disabled={busy}
                className={tab === i ? "active" : ""}
                onClick={() => {
                  setTab(i);
                  setMsg("");
                  setConsent(false);
                }}
              >
                {v}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main className="wrap">
        <small>INDIA &nbsp; / &nbsp; LEGAL WORKSPACE</small>
        <h1>
          {["Prepare a draft", "Review a document", "Ask a legal question"][tab]}
        </h1>
        <p className="intro">
          Use fictional information only. Educational assistance only. Have a
          qualified advocate review any draft.
        </p>
        {msg && <div role="status">{msg}</div>}
        {busy && <p role="status">Working…</p>}
        <fieldset disabled={busy}>
          {tab === 0 && (
            <DraftTab
              specs={specs}
              id={draftId}
              onSelect={setDraftId}
              fields={fields}
              onFieldsChange={setFields}
              provider={provider}
              consent={consent}
              onConsentChange={setConsent}
              busy={busy}
              run={run}
              say={setMsg}
            />
          )}
          {tab === 1 && (
            <ReviewTab
              specs={specs}
              hosted={hosted}
              busy={busy}
              run={run}
              say={setMsg}
            />
          )}
          {tab === 2 && (
            <AskTab
              chats={chats}
              onChatsChange={setChats}
              caseState={caseState}
              onCaseStateChange={setCaseState}
              hosted={hosted}
              provider={provider}
              consent={consent}
              onConsentChange={setConsent}
              run={run}
              onStartDraft={startDraftFromAsk}
              say={setMsg}
            />
          )}
        </fieldset>
        <footer>
          {hosted
            ? "Chat history stays in this tab. Downloads are returned directly. Keep your original files."
            : "Session access lasts for this tab. Files and chat records remain on the server."}
        </footer>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
