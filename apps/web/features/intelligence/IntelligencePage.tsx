"use client";
/** FICO Intelligence — read-only AI-assisted analytics with deterministic fallback. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { Send } from "lucide-react";
import { useRef, useState } from "react";
import { Button, Card, Chip, Eyebrow, Loading, Note, PageHead, inputCls } from "@/components/ui";
import { get, post } from "@/lib/api";

type Status = { llm_configured: boolean; provider: string; deterministic_fallback: boolean; note: string };
type Answer = { answer: string; citations: string[]; intent: string; read_only?: boolean; provider?: string };
type Turn = { role: "user" | "assistant"; text: string; citations?: string[]; intent?: string };

const SUGGESTIONS = [
  "Compare the districts in the latest estimate",
  "Summarise data quality",
  "Which strata have the lowest respondency?",
  "Explain how anomalies are handled",
  "What is the estimated total production?",
];

export default function IntelligencePage() {
  const status = useQuery<Status>({ queryKey: ["intelligence-status"], queryFn: () => get("/intelligence/status") });
  const [turns, setTurns] = useState<Turn[]>([
    { role: "assistant", text: "FICO Intelligence at your service. I read only aggregate results already computed by the statistical engine — I cannot modify records or publish statistics. Ask me about estimates, districts, nonresponse or data quality." },
  ]);
  const [input, setInput] = useState("");
  const listRef = useRef<HTMLDivElement>(null);

  const ask = useMutation({
    mutationFn: (question: string) => post<Answer>("/intelligence/query", { question }),
    onSuccess: (a) => {
      setTurns((prev) => [...prev, { role: "assistant", text: a.answer, citations: a.citations, intent: a.intent }]);
      setTimeout(() => listRef.current?.scrollTo({ top: 999999, behavior: "smooth" }), 50);
    },
    onError: (e) => setTurns((prev) => [...prev, { role: "assistant", text: `Query failed: ${(e as Error).message}` }]),
  });

  function send(q?: string) {
    const question = (q ?? input).trim();
    if (!question) return;
    setTurns((prev) => [...prev, { role: "user", text: question }]);
    setInput("");
    ask.mutate(question);
  }

  return (
    <div>
      <PageHead title="FICO Intelligence"
        sub="Read-only analytics assistance over approved statistical results — with a deterministic fallback that always works."
        actions={<Chip tone={status.data?.llm_configured ? "green" : "neutral"}>
          provider: {status.data?.provider || "…"}
        </Chip>} />

      <div className="grid lg:grid-cols-[1.5fr_1fr] gap-4 items-start">
        <Card>
          <div ref={listRef} className="grid gap-3 max-h-[440px] overflow-y-auto pr-1" aria-live="polite">
            {turns.map((t, i) => (
              <div key={i} className={t.role === "user" ? "flex justify-end" : ""}>
                <div className={`rounded-xl px-4 py-3 max-w-[85%] text-[13px] leading-relaxed ${
                  t.role === "user" ? "bg-ink text-white" : "bg-mist text-ink"}`}>
                  <p className="whitespace-pre-wrap">{t.text}</p>
                  {t.citations && (
                    <p className="text-[11px] opacity-60 mt-2">sources: {t.citations.join(", ")}</p>
                  )}
                </div>
              </div>
            ))}
            {ask.isPending && <Loading label="Analysing…" />}
          </div>
          <form className="flex gap-2 mt-4" onSubmit={(e) => { e.preventDefault(); send(); }}>
            <input className={inputCls} value={input} onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about the latest estimates…" aria-label="Question for FICO Intelligence" />
            <Button type="submit" variant="lime" disabled={ask.isPending || input.trim().length < 3}>
              <Send size={15} />
            </Button>
          </form>
        </Card>

        <div className="grid gap-4">
          <Card>
            <Eyebrow>Try asking</Eyebrow>
            <div className="grid gap-2 mt-3">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => send(s)}
                  className="text-left text-[13px] rounded-lg border border-line px-3 py-2.5 hover:bg-mist transition-colors">
                  {s}
                </button>
              ))}
            </div>
          </Card>
          <Note>
            <strong>Safety model.</strong> The assistant uses authorised, read-only access to
            aggregate results. When no LLM provider is configured (the default), a deterministic
            statistics-backed summariser answers from fixed intents — the workspace never requires
            an API key. Generative answers are only produced from the same controlled context, and
            the assistant can neither mutate approved records nor publish official statistics.
          </Note>
        </div>
      </div>
    </div>
  );
}
