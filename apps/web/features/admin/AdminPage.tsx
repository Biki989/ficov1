"use client";
/** Administration: users, audit logs, jobs, system health. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Chip, Eyebrow, Field, Loading, Metric, PageHead, StatusChip, Table, Td, inputCls } from "@/components/ui";
import { get, patch, post } from "@/lib/api";
import { fmtDate, fmtNum } from "@/lib/format";

type UserRow = { id: string; email: string; full_name: string; role: string; district_id: string | null; is_active: boolean; mfa_enabled: boolean; last_login_at: string | null };
type AuditRow = { id: string; actor_id: string | null; actor_role: string | null; action: string; entity_type: string | null; entity_id: string | null; detail: Record<string, unknown>; created_at: string };
type Job = { id: string; kind: string; status: string; attempts: number; error: string | null; created_at: string };
type System = { environment: string; demo_mode: boolean; api_version: string; jobs: Record<string, number>; users_total: number; imports: { id: string; kind: string; filename: string; total: number; imported: number; skipped: number; created_at: string }[] };

const ROLES = ["super_admin", "state_admin", "district_officer", "field_surveyor", "verification_officer", "statistician", "researcher", "farmer"];

export default function AdminPage() {
  const qc = useQueryClient();
  const users = useQuery<UserRow[]>({ queryKey: ["admin-users"], queryFn: () => get("/admin/users") });
  const logs = useQuery<AuditRow[]>({ queryKey: ["audit"], queryFn: () => get("/admin/audit-logs?page_size=40") });
  const jobs = useQuery<Job[]>({ queryKey: ["jobs"], queryFn: () => get("/admin/jobs") });
  const system = useQuery<System>({ queryKey: ["system"], queryFn: () => get("/admin/system") });
  const [newUser, setNewUser] = useState({ email: "", full_name: "", role: "field_surveyor" });
  const [created, setCreated] = useState<string | null>(null);
  const [tab, setTab] = useState<"users" | "audit" | "system">("users");

  const createUser = useMutation({
    mutationFn: () => post<{ id: string; temporary_password: string }>("/admin/users", newUser),
    onSuccess: (r) => { setCreated(`User created — temporary password: ${r.temporary_password}`); qc.invalidateQueries({ queryKey: ["admin-users"] }); },
    onError: (e) => setCreated((e as Error).message),
  });
  const toggleActive = useMutation({
    mutationFn: (u: UserRow) => patch(`/admin/users/${u.id}`, { is_active: !u.is_active }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });

  return (
    <div>
      <PageHead title="Administration"
        sub="Users, roles and district assignments; audit explorer; background jobs and system health."
        actions={system.data && <Chip tone={system.data.demo_mode ? "warn" : "green"}>
          {system.data.environment} · demo mode {system.data.demo_mode ? "on" : "off"}
        </Chip>} />

      <div className="flex gap-2 mb-4">
        {(["users", "audit", "system"] as const).map((t) => (
          <button key={t} onClick={() => setTab(t)}
            className={`rounded-full px-4 py-1.5 text-[12px] font-bold border capitalize ${
              tab === t ? "bg-ink text-white border-ink" : "bg-white text-muted border-line"}`}>
            {t}
          </button>
        ))}
      </div>

      {tab === "users" && (
        <div className="grid lg:grid-cols-[1fr_320px] gap-4 items-start">
          <Card>
            <h2 className="font-display font-bold text-lg mb-3">Accounts</h2>
            {users.isLoading ? <Loading /> : (
              <Table head={["User", "Role", "Last login", "Status", ""]}>
                {(users.data || []).map((u) => (
                  <tr key={u.id}>
                    <Td><span className="font-semibold">{u.full_name}</span><br /><span className="text-muted text-[11px]">{u.email}</span></Td>
                    <Td><Chip tone="blue">{u.role.replace(/_/g, " ")}</Chip></Td>
                    <Td>{u.last_login_at ? fmtDate(u.last_login_at) : "never"}</Td>
                    <Td><StatusChip status={u.is_active ? "approved" : "cancelled"} /></Td>
                    <Td>
                      <Button variant="outline" className="!min-h-[32px]"
                        onClick={() => toggleActive.mutate(u)}>
                        {u.is_active ? "Deactivate" : "Activate"}
                      </Button>
                    </Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
          <Card>
            <Eyebrow>Invite a user</Eyebrow>
            <Field label="Email"><input className={inputCls} type="email" value={newUser.email}
              onChange={(e) => setNewUser({ ...newUser, email: e.target.value })} /></Field>
            <Field label="Full name"><input className={inputCls} value={newUser.full_name}
              onChange={(e) => setNewUser({ ...newUser, full_name: e.target.value })} /></Field>
            <Field label="Role">
              <select className={inputCls} value={newUser.role} onChange={(e) => setNewUser({ ...newUser, role: e.target.value })}>
                {ROLES.map((r) => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
              </select>
            </Field>
            <Button variant="lime" onClick={() => createUser.mutate()} disabled={createUser.isPending || !newUser.email}>
              {createUser.isPending ? "Creating…" : "Create account"}
            </Button>
            {created && <p className="text-[13px] mt-3 rounded-lg bg-mist px-3 py-2.5 break-words">{created}</p>}
            <p className="text-[11px] text-muted mt-3">
              New accounts must change the temporary password at first sign-in. Role changes and
              deactivations revoke sessions immediately.
            </p>
          </Card>
        </div>
      )}

      {tab === "audit" && (
        <Card>
          <h2 className="font-display font-bold text-lg mb-3">Audit log explorer</h2>
          {logs.isLoading ? <Loading /> : (
            <Table head={["When", "Actor", "Action", "Entity", "Detail"]}>
              {(logs.data || []).map((l) => (
                <tr key={l.id}>
                  <Td>{fmtDate(l.created_at)}</Td>
                  <Td>{l.actor_role || "system"}</Td>
                  <Td><code className="text-xs">{l.action}</code></Td>
                  <Td>{l.entity_type || "—"}</Td>
                  <Td className="max-w-[320px] whitespace-normal"><code className="text-[11px]">{JSON.stringify(l.detail).slice(0, 120)}</code></Td>
                </tr>
              ))}
            </Table>
          )}
        </Card>
      )}

      {tab === "system" && (
        <div className="grid gap-4">
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Metric label="API version" value={system.data?.api_version || "—"} />
            <Metric label="Users" value={fmtNum(system.data?.users_total)} />
            <Metric label="Background jobs" value={fmtNum(Object.values(system.data?.jobs || {}).reduce((a, b) => a + b, 0))}
              sub={Object.entries(system.data?.jobs || {}).map(([k, v]) => `${k}: ${v}`).join(" · ") || "none yet"} />
            <Metric label="Imports" value={fmtNum(system.data?.imports.length)} sub="recent history" />
          </div>
          <Card>
            <h2 className="font-display font-bold text-lg">Job queue</h2>
            {jobs.isLoading ? <Loading /> : !(jobs.data || []).length ? (
              <p className="text-muted text-sm mt-2">No background jobs queued. Large estimation runs and environmental acquisitions appear here.</p>
            ) : (
              <Table head={["Kind", "Status", "Attempts", "Created", "Error"]}>
                {(jobs.data || []).map((j) => (
                  <tr key={j.id}>
                    <Td><code className="text-xs">{j.kind}</code></Td>
                    <Td><StatusChip status={j.status} /></Td>
                    <Td>{j.attempts}</Td>
                    <Td>{fmtDate(j.created_at)}</Td>
                    <Td className="max-w-[260px] whitespace-normal text-[11px] text-danger">{j.error?.slice(0, 100)}</Td>
                  </tr>
                ))}
              </Table>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
