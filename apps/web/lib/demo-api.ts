/**
 * Client-side demonstration API fallback for static/frontend-only deployments
 * (e.g. Vercel without a separate Python backend).
 * All data is synthetic and clearly labelled as demonstration data.
 */

type DemoUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  district_id: string | null;
  language: string;
  is_active: boolean;
  must_change_password?: boolean;
};

const DEMO_PASSWORD = "FicoDemo2026!";

const DEMO_USERS: DemoUser[] = [
  { id: "u-admin", email: "admin@fico.demo", full_name: "Ananya Das (Super Admin)", role: "super_admin", district_id: null, language: "en", is_active: true },
  { id: "u-state", email: "state@fico.demo", full_name: "Bikram Bora (State Admin)", role: "state_admin", district_id: null, language: "en", is_active: true },
  { id: "u-do-kamrup", email: "dofficer.kamrup@fico.demo", full_name: "Ritu Kalita (District Officer)", role: "district_officer", district_id: "dist-kamrup", language: "en", is_active: true },
  { id: "u-surv-1", email: "surveyor1@fico.demo", full_name: "Dipankar Gogoi (Surveyor 1)", role: "field_surveyor", district_id: "dist-kamrup", language: "as", is_active: true },
  { id: "u-surv-2", email: "surveyor2@fico.demo", full_name: "Mousumi Nath (Surveyor 2)", role: "field_surveyor", district_id: "dist-nagaon", language: "as", is_active: true },
  { id: "u-verifier", email: "verifier@fico.demo", full_name: "Pranab Sarma (Verifier)", role: "verification_officer", district_id: null, language: "en", is_active: true },
  { id: "u-stat", email: "statistician@fico.demo", full_name: "Dr. Meenakshi Baruah (Statistician)", role: "statistician", district_id: null, language: "en", is_active: true },
  { id: "u-research", email: "researcher@fico.demo", full_name: "Arjun Hazarika (Researcher)", role: "researcher", district_id: null, language: "en", is_active: true },
  { id: "u-farmer", email: "farmer@fico.demo", full_name: "Hemanta Deka (Farmer)", role: "farmer", district_id: "dist-kamrup", language: "as", is_active: true },
];

const DISTRICTS = [
  { id: "dist-kamrup", name: "Kamrup (demo)", code: "KMP", level: "district", is_synthetic: true },
  { id: "dist-nagaon", name: "Nagaon (demo)", code: "NGN", level: "district", is_synthetic: true },
  { id: "dist-dibrugarh", name: "Dibrugarh (demo)", code: "DBR", level: "district", is_synthetic: true },
];

const SPECIES = [
  { code: "ROHU", common_name_en: "Rohu", common_name_as: "ৰৌ", scientific_name: "Labeo rohita" },
  { code: "CATLA", common_name_en: "Catla", common_name_as: "বাহু", scientific_name: "Labeo catla" },
  { code: "MRIGAL", common_name_en: "Mrigal", common_name_as: "মিৰিকা", scientific_name: "Cirrhinus mrigala" },
  { code: "PANGAS", common_name_en: "Pangas", common_name_as: "পাংগাছ", scientific_name: "Pangasianodon hypophthalmus" },
  { code: "GRASS_CARP", common_name_en: "Grass Carp", common_name_as: "গ্ৰাছ কাৰ্প", scientific_name: "Ctenopharyngodon idella" },
];

const RESOURCES = Array.from({ length: 24 }, (_, idx) => {
  const dist = DISTRICTS[idx % DISTRICTS.length];
  const sizeClass = idx % 3 === 0 ? "small (<0.2 ha)" : idx % 3 === 1 ? "medium (0.2-1 ha)" : "large (>1 ha)";
  const area = Number((0.15 + (idx % 7) * 0.22).toFixed(2));
  return {
    id: `res-${idx + 1}`,
    code: `ASM-${dist.code}-${String(1001 + idx)}`,
    name: `${dist.name.replace(" (demo)", "")} Pond #${idx + 1}`,
    resource_type: idx % 4 === 0 ? "tank" : "pond",
    district_id: dist.id,
    district_name: dist.name,
    block_name: `Block ${(idx % 4) + 1} (demo)`,
    village_name: `Village ${(idx % 8) + 1} (demo)`,
    area_ha: area,
    size_class: sizeClass,
    intensity_class: idx % 2 === 0 ? "semi-intensive" : "extensive",
    ownership_type: idx % 3 === 0 ? "community" : "private",
    latitude: Number((26.1 + (idx % 5) * 0.12).toFixed(5)),
    longitude: Number((91.7 + (idx % 6) * 0.28).toFixed(5)),
    status: idx % 9 === 0 ? "pending_verification" : "verified",
    version: 1,
    is_synthetic: true,
    updated_at: "2026-12-10T10:00:00Z",
  };
});

const HARVESTS = Array.from({ length: 18 }, (_, idx) => {
  const res = RESOURCES[idx % RESOURCES.length];
  const sp = SPECIES[idx % SPECIES.length];
  const kg = Number((180 + (idx * 73) % 620).toFixed(1));
  return {
    id: `harv-${idx + 1}`,
    resource_id: res.id,
    resource_code: res.code,
    resource_name: res.name,
    district_name: res.district_name,
    harvest_date: `2026-11-${String((idx % 28) + 1).padStart(2, "0")}`,
    total_weight_kg: kg,
    measurement_method: idx % 3 === 0 ? "weighed" : "farmer_estimated",
    species_lines: [{ species_code: sp.code, species_name: sp.common_name_en, weight_kg: kg }],
    status: idx % 5 === 0 ? "flagged" : "verified",
    is_farmer_reported: idx % 2 === 0,
  };
});

const EST_RUN = {
  id: "run-demo-2026q4",
  domain: "state",
  status: "completed",
  estimator_id: "stratified_srswor_fpc_v1",
  created_at: "2026-12-12T09:15:00Z",
  finished_at: "2026-12-12T09:15:04Z",
  random_seed: 20260101,
  code_version: "1.0.0-demo",
  warnings: ["Demonstration run on deterministic synthetic dataset (1,200 frame units, 345 sampled)."],
  state_total: {
    estimate_kg: 1060652.5,
    standard_error_kg: 38420.4,
    ci_lower_kg: 985348.5,
    ci_upper_kg: 1135956.5,
    rse_percent: 3.62,
    productivity_kg_per_ha: 2410.6,
    sample_n: 244,
    population_n: 1200,
    period: "2026 Q4 (demo)",
  },
  districts: [
    { domain: "Kamrup (demo)", estimate_kg: 412300, se_kg: 21400, ci_lower_kg: 370356, ci_upper_kg: 454244, rse_percent: 5.19 },
    { domain: "Nagaon (demo)", estimate_kg: 368950, se_kg: 19800, ci_lower_kg: 330142, ci_upper_kg: 407758, rse_percent: 5.37 },
    { domain: "Dibrugarh (demo)", estimate_kg: 279402.5, se_kg: 16250, ci_lower_kg: 247552.5, ci_upper_kg: 311252.5, rse_percent: 5.82 },
  ],
  species: [
    { code: "ROHU", estimate_kg: 382000, se_kg: 16400, rse_percent: 4.29 },
    { code: "CATLA", estimate_kg: 291400, se_kg: 14200, rse_percent: 4.87 },
    { code: "MRIGAL", estimate_kg: 198200, se_kg: 11100, rse_percent: 5.6 },
    { code: "PANGAS", estimate_kg: 118500, se_kg: 8900, rse_percent: 7.51 },
    { code: "GRASS_CARP", estimate_kg: 70552.5, se_kg: 6100, rse_percent: 8.65 },
  ],
};

const REPORTS = [
  { id: "rep-1", kind: "state_production_summary", title: "State Aquaculture Production Summary (2026 Q4 Demo)", status: "ready", created_at: "2026-12-12T10:00:00Z" },
  { id: "rep-2", kind: "sampling_design_audit", title: "Sampling Design & Inclusion Weights Audit", status: "ready", created_at: "2026-12-11T15:30:00Z" },
];

const PUBLICATIONS = [
  {
    id: "pub-1",
    title: "Assam Pond & Tank Aquaculture Production Estimate — Q4 2026 (Demonstration)",
    summary: "Design-based stratified SRSWOR estimate across 3 synthetic demonstration districts with 95% Satterthwaite-t confidence intervals.",
    status: "published",
    published_at: "2026-12-13T12:00:00Z",
    report_id: "rep-1",
  },
];

const VERIFICATION_TASKS = [
  { id: "vt-1", kind: "outlier_yield", status: "open", resource_code: "ASM-KMP-1003", reason: "Reported yield 7,850 kg/ha exceeds stratum upper fence", created_at: "2026-12-14T08:20:00Z" },
  { id: "vt-2", kind: "gps_drift", status: "open", resource_code: "ASM-NGN-1008", reason: "Visit GPS 185m from registered pond centroid", created_at: "2026-12-14T09:10:00Z" },
  { id: "vt-3", kind: "random_5pct", status: "resolved", resource_code: "ASM-DBR-1012", reason: "Random 5% quality audit — verified with weighing slip", created_at: "2026-12-13T14:00:00Z" },
];

const QUESTIONNAIRES = [
  {
    id: "q-harvest-v1",
    title: "Pond Harvest & Disposition Survey (v1)",
    version: 1,
    status: "published",
    questions: [
      { id: "q1", label: "Pond water spread area (ha)", type: "number", unit: "ha", required: true },
      { id: "q2", label: "Total harvested weight (kg)", type: "number", unit: "kg", required: true },
      { id: "q3", label: "Measurement method", type: "select", options: ["weighed", "farmer_estimated"], required: true },
    ],
  },
];

function demoError(status: number, code: string, message: string): never {
  const err = new Error(message) as Error & { status: number; code: string; fieldErrors: string[] };
  err.status = status;
  err.code = code;
  err.fieldErrors = [];
  throw err;
}

function getCurrentDemoUser(): DemoUser | null {
  if (typeof window === "undefined") return null;
  const token = window.localStorage.getItem("fico.token");
  if (!token || !token.startsWith("demo-token:")) return null;
  const id = token.slice("demo-token:".length);
  return DEMO_USERS.find((u) => u.id === id) || null;
}

export async function handleDemoRequest<T = unknown>(
  rawPath: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method || "GET").toUpperCase();
  const [pathname, queryStr] = rawPath.split("?");
  const params = new URLSearchParams(queryStr || "");
  const body = options.body ? JSON.parse(String(options.body)) : {};

  // Auth endpoints
  if (pathname === "/auth/login" && method === "POST") {
    const email = String(body.email || "").trim().toLowerCase();
    const password = String(body.password || "");
    const user = DEMO_USERS.find((u) => u.email === email);
    if (!user || password !== DEMO_PASSWORD) {
      demoError(401, "INVALID_CREDENTIALS", "Invalid email or password (use FicoDemo2026!)");
    }
    return {
      access_token: `demo-token:${user.id}`,
      refresh_token: `demo-refresh:${user.id}`,
      user,
    } as T;
  }

  if (pathname === "/auth/me" && method === "GET") {
    const user = getCurrentDemoUser();
    if (!user) demoError(401, "UNAUTHORIZED", "Not authenticated");
    return user as T;
  }

  if (pathname === "/auth/logout" && method === "POST") {
    return { ok: true } as T;
  }

  // Public & meta
  if (pathname === "/health") {
    return { status: "ok", service: "fico-demo-client", version: "1.0.0" } as T;
  }
  if (pathname === "/regions") {
    return DISTRICTS as T;
  }
  if (pathname === "/species") {
    return SPECIES as T;
  }
  if (pathname === "/public/statistics") {
    return {
      is_synthetic: true,
      period: EST_RUN.state_total.period,
      state_total_kg: EST_RUN.state_total.estimate_kg,
      ci_lower_kg: EST_RUN.state_total.ci_lower_kg,
      ci_upper_kg: EST_RUN.state_total.ci_upper_kg,
      rse_percent: EST_RUN.state_total.rse_percent,
      productivity_kg_per_ha: EST_RUN.state_total.productivity_kg_per_ha,
      sample_n: EST_RUN.state_total.sample_n,
      population_n: EST_RUN.state_total.population_n,
      districts: EST_RUN.districts,
      species: EST_RUN.species,
    } as T;
  }
  if (pathname === "/public/publications") {
    return PUBLICATIONS as T;
  }

  // Estimation & dashboard
  if (pathname === "/estimation/dashboard") {
    return {
      has_estimate: true,
      run: {
        id: EST_RUN.id,
        finished_at: EST_RUN.finished_at,
        estimator_id: EST_RUN.estimator_id,
        warnings: EST_RUN.warnings,
        random_seed: EST_RUN.random_seed,
        code_version: EST_RUN.code_version,
      },
      state_total: EST_RUN.state_total,
      districts: EST_RUN.districts,
      species: EST_RUN.species,
      operations: {
        registered_resources: 1200,
        total_assignments: 345,
        approved_visits: 244,
        pending_verification: 8,
        open_verification_tasks: VERIFICATION_TASKS.filter((t) => t.status === "open").length,
      },
    } as T;
  }
  if (pathname === "/estimation/runs" && method === "GET") {
    return [EST_RUN] as T;
  }
  if (pathname === "/estimation/runs" && method === "POST") {
    return { run_id: EST_RUN.id, status: "completed" } as T;
  }
  if (pathname.startsWith("/estimation/runs/")) {
    return EST_RUN as T;
  }

  // Resources
  if (pathname === "/resources" && method === "GET") {
    const pageSize = Number(params.get("page_size") || 50);
    const items = RESOURCES.slice(0, pageSize);
    return { items, total: RESOURCES.length, page: 1, page_size: pageSize, pages: 1 } as T;
  }
  if (pathname === "/resources" && method === "POST") {
    const created = {
      id: `res-${Date.now()}`,
      code: body.code || `ASM-DEMO-${Math.floor(1000 + Math.random() * 9000)}`,
      name: body.name || "New Demo Pond",
      resource_type: body.resource_type || "pond",
      district_id: body.district_id || "dist-kamrup",
      district_name: "Kamrup (demo)",
      area_ha: Number(body.area_ha || 0.5),
      status: "verified",
      version: 1,
      is_synthetic: true,
    };
    RESOURCES.unshift(created as (typeof RESOURCES)[number]);
    return created as T;
  }
  if (pathname.startsWith("/resources/")) {
    const id = pathname.split("/")[2];
    const found = RESOURCES.find((r) => r.id === id) || RESOURCES[0];
    return { ...found, versions: [{ version: 1, changed_at: found.updated_at, note: "Initial synthetic record" }] } as T;
  }

  // Harvest
  if (pathname === "/harvest" && method === "GET") {
    const pageSize = Number(params.get("page_size") || 50);
    return { items: HARVESTS.slice(0, pageSize), total: HARVESTS.length, page: 1, page_size: pageSize, pages: 1 } as T;
  }
  if (pathname === "/harvest" && method === "POST") {
    const created = {
      id: `harv-${Date.now()}`,
      resource_id: body.resource_id || RESOURCES[0].id,
      resource_code: RESOURCES[0].code,
      resource_name: RESOURCES[0].name,
      district_name: "Kamrup (demo)",
      harvest_date: body.harvest_date || new Date().toISOString().slice(0, 10),
      total_weight_kg: Number(body.total_weight_kg || 125),
      measurement_method: body.measurement_method || "farmer_estimated",
      species_lines: body.species_lines || [{ species_code: "ROHU", species_name: "Rohu", weight_kg: 125 }],
      status: "verified",
      is_farmer_reported: true,
    };
    HARVESTS.unshift(created);
    return created as T;
  }

  // Frames & Sampling
  if (pathname === "/frames" && method === "GET") {
    return [{ id: "frame-2026q4", name: "Assam Pond & Tank Frame Q4 2026 (demo)", status: "frozen", resource_count: 1200, created_at: "2026-11-01T00:00:00Z" }] as T;
  }
  if (pathname === "/frames" && method === "POST") {
    return { id: `frame-${Date.now()}`, resource_count: 1200 } as T;
  }
  if (pathname.endsWith("/freeze")) {
    return { ok: true, status: "frozen" } as T;
  }
  if (pathname === "/sampling/designs" && method === "GET") {
    return [{ id: "des-2026q4", name: "Stratified SRSWOR Q4 2026 (demo)", status: "approved", sample_size: 345, seed: 20260101, created_at: "2026-11-05T00:00:00Z" }] as T;
  }
  if (pathname.startsWith("/sampling/designs/")) {
    if (pathname.endsWith("/select")) return { selected: 345 } as T;
    if (pathname.endsWith("/approve")) return { assignments_created: 345 } as T;
    return {
      id: "des-2026q4",
      name: "Stratified SRSWOR Q4 2026 (demo)",
      status: "approved",
      sample_size: 345,
      seed: 20260101,
      strata: DISTRICTS.map((d, i) => ({ stratum: d.name, population_n: 400, sample_n: 115, weight: 3.48 + i * 0.05 })),
      selections: RESOURCES.slice(0, 10).map((r) => ({ resource_id: r.id, code: r.code, district: r.district_name, inclusion_prob: 0.2875, weight: 3.48 })),
    } as T;
  }

  // Surveys & Questionnaires
  if (pathname === "/surveys/cycles") {
    if (method === "POST") return { id: `cyc-${Date.now()}` } as T;
    return [{ id: "cyc-2026q4", name: "Q4 2026 Production Survey (demo)", status: "active", start_date: "2026-10-01", end_date: "2026-12-31" }] as T;
  }
  if (pathname === "/surveys/assignments") {
    const items = RESOURCES.slice(0, 12).map((r, i) => ({
      id: `asgn-${i + 1}`,
      resource_id: r.id,
      resource_code: r.code,
      resource_name: r.name,
      district_name: r.district_name,
      surveyor_email: "surveyor1@fico.demo",
      status: i < 6 ? "approved" : i < 9 ? "submitted" : "assigned",
      due_date: "2026-12-20",
    }));
    return { items, total: items.length, page: 1, page_size: 50, pages: 1 } as T;
  }
  if (pathname === "/surveys/workload") {
    return [
      { surveyor_email: "surveyor1@fico.demo", assigned: 58, completed: 44, nonresponse: 6 },
      { surveyor_email: "surveyor2@fico.demo", assigned: 56, completed: 41, nonresponse: 5 },
    ] as T;
  }
  if (pathname === "/surveys/questionnaires" && method === "GET") {
    return QUESTIONNAIRES as T;
  }
  if (pathname === "/surveys/questionnaires/validate") {
    return { valid: true, errors: [] } as T;
  }
  if (pathname.startsWith("/surveys/questionnaires/")) {
    return QUESTIONNAIRES[0] as T;
  }
  if (pathname.startsWith("/surveys/")) {
    return { ok: true } as T;
  }

  // Verification
  if (pathname === "/verification/tasks" && method === "GET") {
    const status = params.get("status");
    const items = status ? VERIFICATION_TASKS.filter((t) => t.status === status) : VERIFICATION_TASKS;
    return { items, total: items.length, page: 1, page_size: 50, pages: 1 } as T;
  }
  if (pathname === "/verification/tasks/generate") {
    return { created: 0 } as T;
  }
  if (pathname.includes("/verification/tasks/") && pathname.endsWith("/resolve")) {
    const id = pathname.split("/")[3];
    const task = VERIFICATION_TASKS.find((t) => t.id === id);
    if (task) task.status = "resolved";
    return { ok: true } as T;
  }

  // Environment
  if (pathname === "/environment/sources") {
    return {
      sources: [
        { id: "open_meteo", name: "Open-Meteo Historical Weather", licence: "CC BY 4.0", resolution: "~9 km" },
        { id: "nasa_power", name: "NASA POWER Agroclimatology", licence: "Public Domain", resolution: "0.5° × 0.5°" },
      ],
      note: "Demonstration mode displays cached synthetic environment series.",
    } as T;
  }
  if (pathname.startsWith("/environment/resources/")) {
    return {
      observations: [
        { date: "2026-12-10", temp_c: 22.4, precip_mm: 0.0, source: "open_meteo", freshness: "demo" },
        { date: "2026-12-11", temp_c: 23.1, precip_mm: 1.2, source: "open_meteo", freshness: "demo" },
        { date: "2026-12-12", temp_c: 21.8, precip_mm: 0.0, source: "open_meteo", freshness: "demo" },
      ],
    } as T;
  }

  // Intelligence (read-only AI assistant)
  if (pathname === "/intelligence/status") {
    return { available: true, mode: "deterministic_demo", model: "fico-stats-fallback" } as T;
  }
  if (pathname === "/intelligence/query" && method === "POST") {
    return {
      answer: `Based on the latest demonstration estimation run (${EST_RUN.id}), total estimated production is ${EST_RUN.state_total.estimate_kg.toLocaleString()} kg (95% CI: ${EST_RUN.state_total.ci_lower_kg.toLocaleString()}–${EST_RUN.state_total.ci_upper_kg.toLocaleString()} kg, RSE ${EST_RUN.state_total.rse_percent}%). Kamrup leads at 412,300 kg, followed by Nagaon (368,950 kg) and Dibrugarh (279,402.5 kg).`,
      citations: ["estimation_run:run-demo-2026q4", "domain:state", "domain:districts"],
      mode: "deterministic_demo",
    } as T;
  }

  // Reports & Publications
  if (pathname === "/reports" && method === "GET") return REPORTS as T;
  if (pathname === "/reports/kinds") {
    return [
      { kind: "state_production_summary", title: "State Production Summary" },
      { kind: "district_breakdown", title: "District Breakdown" },
      { kind: "sampling_design_audit", title: "Sampling Design Audit" },
    ] as T;
  }
  if (pathname === "/reports/publications") return PUBLICATIONS as T;
  if (pathname === "/reports/generate") {
    const rep = { id: `rep-${Date.now()}`, kind: body.kind || "state_production_summary", title: `Generated ${body.kind || "Report"} (demo)`, status: "ready", created_at: new Date().toISOString() };
    REPORTS.unshift(rep);
    return { id: rep.id } as T;
  }
  if (pathname.startsWith("/reports/")) {
    return { id: `pub-${Date.now()}`, status: "published" } as T;
  }

  // Admin
  if (pathname === "/admin/users" && method === "GET") {
    const roleFilter = params.get("role");
    return (roleFilter ? DEMO_USERS.filter((u) => u.role === roleFilter) : DEMO_USERS) as T;
  }
  if (pathname === "/admin/users" && method === "POST") {
    return { id: `u-${Date.now()}`, temporary_password: DEMO_PASSWORD } as T;
  }
  if (pathname.startsWith("/admin/users/") && method === "PATCH") {
    return { ok: true } as T;
  }
  if (pathname === "/admin/audit-logs") {
    return [
      { id: "aud-1", actor: "admin@fico.demo", action: "estimation.run.completed", target: EST_RUN.id, created_at: "2026-12-12T09:15:04Z" },
      { id: "aud-2", actor: "state@fico.demo", action: "sampling.design.approved", target: "des-2026q4", created_at: "2026-11-05T11:20:00Z" },
    ] as T;
  }
  if (pathname === "/admin/jobs") {
    return [{ id: "job-1", kind: "estimation", status: "completed", created_at: "2026-12-12T09:15:00Z" }] as T;
  }
  if (pathname === "/admin/system") {
    return { status: "ok", mode: "client_demo", database: "synthetic_in_memory", version: "1.0.0" } as T;
  }

  return {} as T;
}
