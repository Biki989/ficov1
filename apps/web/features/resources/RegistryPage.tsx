"use client";
/** Resource registry: search, filters, CRUD, CSV/GeoJSON import. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Upload } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";
import {
  Button, Card, Chip, EmptyState, ErrorState, Field, Loading, PageHead,
  StatusChip, Table, Td, inputCls,
} from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtHa, fmtNum } from "@/lib/format";

type Region = { id: string; level: string; name: string; code: string };
type Resource = {
  id: string; resource_code: string; kind: string; name: string | null;
  district_id: string; status: string; surface_area_ha: number;
  intensity: string | null; ownership: string | null; is_synthetic: boolean;
};
type Page<T> = { items: T[]; total: number; page: number; page_size: number; pages: number };

export default function RegistryPage() {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("");
  const [intensity, setIntensity] = useState("");
  const [page, setPage] = useState(1);
  const [showCreate, setShowCreate] = useState(false);
  const [importMsg, setImportMsg] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const qc = useQueryClient();

  const resources = useQuery<Page<Resource>>({
    queryKey: ["resources", q, kind, intensity, page],
    queryFn: () => get<Page<Resource>>(
      `/resources?page=${page}&page_size=25${q ? `&q=${encodeURIComponent(q)}` : ""}${kind ? `&kind=${kind}` : ""}${intensity ? `&intensity=${intensity}` : ""}`),
  });
  const regions = useQuery<Region[]>({ queryKey: ["regions"], queryFn: () => get("/regions?level=district") });

  const importCsv = useMutation({
    mutationFn: async (file: File) => {
      const body = new FormData();
      body.append("file", file);
      const token = typeof window !== "undefined" ? window.localStorage.getItem("fico.token") : null;
      const resp = await fetch(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/resources/import`, {
        method: "POST", headers: token ? { Authorization: `Bearer ${token}` } : {}, body,
      });
      if (!resp.ok) throw new Error((await resp.json().catch(() => ({}))).detail?.message || "Import failed");
      return resp.json() as Promise<{ imported: number; skipped: number; total_errors: number }>;
    },
    onSuccess: (r) => {
      setImportMsg(`Imported ${r.imported} resources, skipped ${r.skipped} (${r.total_errors} validation issues).`);
      qc.invalidateQueries({ queryKey: ["resources"] });
    },
    onError: (e) => setImportMsg(`Import failed: ${(e as Error).message}`),
  });

  const districtName = (id: string) =>
    regions.data?.find((r) => r.id === id)?.name.replace(" (demo)", "") || id.slice(0, 8);

  return (
    <div>
      <PageHead title="Resource registry"
        sub="The versioned frame of ponds and tanks — every change snapshot-recorded."
        actions={
          <>
            <Button variant="outline" onClick={() => fileRef.current?.click()} disabled={importCsv.isPending}>
              <Upload size={15} /> Import CSV
            </Button>
            <input ref={fileRef} type="file" accept=".csv" className="hidden"
              onChange={(e) => e.target.files?.[0] && importCsv.mutate(e.target.files[0])}
              aria-label="CSV file to import" />
            <Button variant="lime" onClick={() => setShowCreate(!showCreate)}>
              <Plus size={15} /> Register resource
            </Button>
          </>
        } />

      {importMsg && <p className="rounded-lg bg-[#E9F0EB] border-l-[3px] border-ok px-4 py-3 text-sm mb-4">{importMsg}</p>}

      {showCreate && <CreateResourcePanel regions={regions.data || []} onDone={() => { setShowCreate(false); qc.invalidateQueries({ queryKey: ["resources"] }); }} />}

      <Card className="mt-4">
        <div className="flex flex-wrap gap-2.5">
          <input className={`${inputCls} sm:max-w-xs`} placeholder="Search code or name…"
            value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search resources" />
          <select className={`${inputCls} sm:w-40`} value={kind} onChange={(e) => { setKind(e.target.value); setPage(1); }} aria-label="Filter by kind">
            <option value="">All kinds</option><option value="pond">Ponds</option><option value="tank">Tanks</option>
          </select>
          <select className={`${inputCls} sm:w-48`} value={intensity} onChange={(e) => { setIntensity(e.target.value); setPage(1); }} aria-label="Filter by intensity">
            <option value="">All intensities</option>
            <option value="extensive">Extensive</option><option value="semi_intensive">Semi-intensive</option><option value="intensive">Intensive</option>
          </select>
          <span className="text-[13px] text-muted self-center ml-auto tabular-nums">
            {fmtNum(resources.data?.total)} resources
          </span>
        </div>

        {resources.isLoading ? <Loading /> : resources.error ? (
          <ErrorState message={(resources.error as Error).message} retry={() => resources.refetch()} />
        ) : !resources.data?.items.length ? (
          <EmptyState title="No resources match" body="Adjust the filters, or register the first pond or tank." />
        ) : (
          <>
            <Table head={["ID", "Name", "Type", "District", "Area", "Intensity", "Status", ""]}>
              {resources.data.items.map((r) => (
                <tr key={r.id}>
                  <Td><span className="font-semibold">{r.resource_code}</span>{r.is_synthetic && <Chip tone="neutral" className="ml-2">demo</Chip>}</Td>
                  <Td>{r.name || "—"}</Td>
                  <Td className="capitalize">{r.kind}</Td>
                  <Td>{districtName(r.district_id)}</Td>
                  <Td>{fmtHa(r.surface_area_ha)}</Td>
                  <Td className="capitalize">{r.intensity?.replace(/_/g, " ") || "—"}</Td>
                  <Td><StatusChip status={r.status} /></Td>
                  <Td><Link href={`/command/resources/${r.id}`} className="text-[13px] font-bold underline underline-offset-2">Open →</Link></Td>
                </tr>
              ))}
            </Table>
            <div className="flex items-center justify-between mt-4 text-[13px]">
              <span className="text-muted tabular-nums">Page {resources.data.page} of {resources.data.pages}</span>
              <div className="flex gap-2">
                <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <Button variant="outline" disabled={page >= resources.data.pages} onClick={() => setPage(page + 1)}>Next</Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}

function CreateResourcePanel({ regions, onDone }: { regions: Region[]; onDone: () => void }) {
  const [form, setForm] = useState({
    kind: "pond", name: "", district_id: regions[0]?.id || "", latitude: "26.2",
    longitude: "92.0", surface_area_ha: "0.4", avg_depth_m: "", intensity: "semi_intensive",
    ownership: "private_individual", water_source: "rainfall",
  });
  const [error, setError] = useState<string | null>(null);
  const create = useMutation({
    mutationFn: () => post("/resources", {
      ...form,
      latitude: parseFloat(form.latitude), longitude: parseFloat(form.longitude),
      surface_area_ha: parseFloat(form.surface_area_ha),
      avg_depth_m: form.avg_depth_m ? parseFloat(form.avg_depth_m) : null,
      species_json: [],
    }),
    onSuccess: onDone,
    onError: (e) => setError((e as Error).message),
  });

  const set = (k: string) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm({ ...form, [k]: e.target.value });

  return (
    <Card className="mt-4">
      <h2 className="font-display font-bold text-lg">Register a pond or tank</h2>
      <p className="text-muted text-sm mt-1">Coordinates are captured here or in the field via GPS; the resource gets a unique code and an initial version snapshot.</p>
      <div className="grid md:grid-cols-3 gap-x-4">
        <Field label="Type" required>
          <select className={inputCls} value={form.kind} onChange={set("kind")} aria-label="Resource type">
            <option value="pond">Pond</option><option value="tank">Tank</option>
          </select>
        </Field>
        <Field label="Name">
          <input className={inputCls} value={form.name} onChange={set("name")} placeholder="Optional label" />
        </Field>
        <Field label="District" required>
          <select className={inputCls} value={form.district_id} onChange={set("district_id")} aria-label="District">
            {regions.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </Field>
        <Field label="Latitude" required hint="±90">
          <input className={inputCls} type="number" step="0.000001" value={form.latitude} onChange={set("latitude")} />
        </Field>
        <Field label="Longitude" required hint="±180">
          <input className={inputCls} type="number" step="0.000001" value={form.longitude} onChange={set("longitude")} />
        </Field>
        <Field label="Surface area (ha)" required>
          <input className={inputCls} type="number" step="0.01" min="0.01" value={form.surface_area_ha} onChange={set("surface_area_ha")} />
        </Field>
        <Field label="Average depth (m)">
          <input className={inputCls} type="number" step="0.1" min="0.3" value={form.avg_depth_m} onChange={set("avg_depth_m")} />
        </Field>
        <Field label="Farming intensity">
          <select className={inputCls} value={form.intensity} onChange={set("intensity")} aria-label="Farming intensity">
            <option value="extensive">Extensive</option><option value="semi_intensive">Semi-intensive</option><option value="intensive">Intensive</option>
          </select>
        </Field>
        <Field label="Ownership">
          <select className={inputCls} value={form.ownership} onChange={set("ownership")} aria-label="Ownership">
            <option value="private_individual">Private</option><option value="community">Community</option><option value="government">Government</option>
          </select>
        </Field>
      </div>
      {error && <p role="alert" className="text-danger text-sm font-semibold mb-2">{error}</p>}
      <div className="flex gap-2">
        <Button variant="lime" onClick={() => create.mutate()} disabled={create.isPending}>
          {create.isPending ? "Saving…" : "Register resource"}
        </Button>
        <Button variant="ghost" onClick={onDone}>Cancel</Button>
      </div>
    </Card>
  );
}
