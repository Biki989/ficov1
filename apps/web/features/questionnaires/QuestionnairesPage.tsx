"use client";
/** Questionnaire builder: versioned definitions, validation, preview. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Chip, Eyebrow, Field, Loading, Note, PageHead, inputCls } from "@/components/ui";
import { get, post } from "@/lib/api";

type Questionnaire = { id: string; name: string; kind: string; version_no: number; status: string; sections: number; questions: number };
type Question = { id: string; type: string; label: string; unit?: string; required?: boolean; options?: string[]; min?: number; max?: number; conditional_on?: string; conditional_values?: unknown[] };
type Section = { title: string; questions: Question[] };

const KINDS = ["baseline", "periodic", "harvest_observation", "sample_weighing", "nonresponse", "resource_verification"];

export default function QuestionnairesPage() {
  const qc = useQueryClient();
  const list = useQuery<Questionnaire[]>({ queryKey: ["questionnaires"], queryFn: () => get("/surveys/questionnaires") });
  const [selected, setSelected] = useState<Questionnaire | null>(null);
  const detail = useQuery<{ definition_json: { sections: Section[] }; multilingual_json: Record<string, unknown> }>({
    queryKey: ["questionnaire", selected?.id],
    queryFn: () => get(`/surveys/questionnaires/${selected!.id}`),
    enabled: !!selected,
  });
  const [previewMode, setPreviewMode] = useState(false);
  const [builder, setBuilder] = useState<{ name: string; kind: string; sections: Section[] }>({
    name: "Custom survey", kind: "baseline", sections: [{ title: "Section 1", questions: [] }],
  });
  const [validateMsg, setValidateMsg] = useState<string | null>(null);

  const validate = useMutation({
    mutationFn: () => post<{ valid: boolean; errors: string[] }>("/surveys/questionnaires/validate", {
      name: builder.name, kind: builder.kind, definition_json: { sections: builder.sections },
    }),
    onSuccess: (r) => setValidateMsg(r.valid ? "Definition is valid." : r.errors.join(" · ")),
  });
  const create = useMutation({
    mutationFn: () => post<{ id: string }>("/surveys/questionnaires", {
      name: builder.name, kind: builder.kind, definition_json: { sections: builder.sections },
    }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["questionnaires"] }); setValidateMsg("Published as a new version."); },
    onError: (e) => setValidateMsg((e as Error).message),
  });

  const addQuestion = () => {
    const sections = [...builder.sections];
    sections[0] = {
      ...sections[0],
      questions: [...sections[0].questions, { id: `q${Date.now().toString(36)}`, type: "number", label: "New question", unit: "kg", required: false }],
    };
    setBuilder({ ...builder, sections });
  };

  return (
    <div>
      <PageHead title="Questionnaire builder"
        sub="Versioned questionnaire definitions with validation rules, units and multilingual labels. Published versions stay reproducible." />

      <div className="grid lg:grid-cols-3 gap-4 items-start">
        <Card>
          <Eyebrow>Published instruments</Eyebrow>
          {list.isLoading ? <Loading /> : (
            <ul className="grid gap-2 mt-3">
              {(list.data || []).map((q) => (
                <li key={q.id}>
                  <button onClick={() => setSelected(q)}
                    className={`w-full text-left rounded-xl border px-3.5 py-3 ${
                      selected?.id === q.id ? "border-ink bg-mist" : "border-line hover:bg-mist"}`}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[13px] font-bold">{q.name}</span>
                      <Chip tone="green">v{q.version_no}</Chip>
                    </div>
                    <p className="text-[11px] text-muted mt-1">{q.kind} · {q.sections} sections · {q.questions} questions</p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card>
          <Eyebrow>{selected ? "Definition preview" : "Choose an instrument"}</Eyebrow>
          {selected && detail.data && (
            <div className="mt-3">
              <Button variant="outline" className="mb-3" onClick={() => setPreviewMode(!previewMode)}>
                {previewMode ? "Exit preview" : "Preview as surveyor"}
              </Button>
              {previewMode ? (
                <div className="grid gap-3">
                  {detail.data.definition_json.sections.map((s, si) => (
                    <div key={si} className="rounded-xl border border-line p-4">
                      <p className="font-bold text-[13px]">{s.title}</p>
                      {s.questions.map((qq) => (
                        <Field key={qq.id} label={`${qq.label}${qq.unit ? ` (${qq.unit})` : ""}`} required={qq.required}>
                          {qq.type === "single_choice" || qq.type === "multiple_choice" ? (
                            <select className={inputCls} disabled>
                              {(qq.options || []).map((o) => <option key={o}>{o}</option>)}
                            </select>
                          ) : qq.type === "date" ? (
                            <input className={inputCls} type="date" disabled />
                          ) : qq.type === "photo" ? (
                            <div className="rounded-lg border-2 border-dashed border-line px-4 py-5 text-center text-muted text-xs">camera capture placeholder</div>
                          ) : (
                            <input className={inputCls} type={qq.type === "number" ? "number" : "text"}
                              placeholder={qq.type === "number" ? "0" : "answer"} disabled />
                          )}
                        </Field>
                      ))}
                    </div>
                  ))}
                </div>
              ) : (
                <ul className="grid gap-2 text-[13px]">
                  {detail.data.definition_json.sections.map((s, i) => (
                    <li key={i}>
                      <p className="font-bold">{i + 1}. {s.title}</p>
                      <ul className="mt-1 grid gap-1 text-muted">
                        {s.questions.map((qq) => (
                          <li key={qq.id}>
                            • {qq.label} <Chip tone="neutral">{qq.type}</Chip>
                            {qq.required && <Chip tone="warn">required</Chip>}
                            {qq.unit && <span className="text-[11px]"> [{qq.unit}]</span>}
                            {qq.conditional_on && <span className="text-[11px]"> if {qq.conditional_on}</span>}
                          </li>
                        ))}
                      </ul>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}
          {!selected && <p className="text-muted text-sm mt-3">Select a published questionnaire to inspect its structure.</p>}
        </Card>

        <Card>
          <Eyebrow>Build a new version</Eyebrow>
          <div className="mt-3">
            <Field label="Name"><input className={inputCls} value={builder.name} onChange={(e) => setBuilder({ ...builder, name: e.target.value })} /></Field>
            <Field label="Kind">
              <select className={inputCls} value={builder.kind} onChange={(e) => setBuilder({ ...builder, kind: e.target.value })}>
                {KINDS.map((k) => <option key={k} value={k}>{k.replace(/_/g, " ")}</option>)}
              </select>
            </Field>
            <div className="rounded-xl border border-line p-3.5 text-[12px] text-muted">
              Section 1: {builder.sections[0].questions.length} question(s)
            </div>
            <div className="flex flex-wrap gap-2 mt-3">
              <Button variant="outline" onClick={addQuestion}>Add question</Button>
              <Button variant="outline" onClick={() => validate.mutate()} disabled={validate.isPending}>Validate</Button>
              <Button variant="lime" onClick={() => create.mutate()} disabled={create.isPending}>Publish</Button>
            </div>
            {validateMsg && <p className="text-[13px] mt-3 rounded-lg bg-mist px-3 py-2.5">{validateMsg}</p>}
          </div>
        </Card>
      </div>

      <Note>
        Validation enforces unique question IDs, supported types, units on numeric questions and
        forward-only conditional references — the same rules the survey endpoints apply on submission.
      </Note>
    </div>
  );
}
