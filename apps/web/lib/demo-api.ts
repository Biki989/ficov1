/**
 * Client-side demonstration API fallback for standalone frontend deployments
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
  mfa_enabled: boolean;
  last_login_at: string | null;
  must_change_password?: boolean;
};

const DEMO_PASSWORD = "FicoDemo2026!";

const DEMO_USERS: DemoUser[] = [
  { id: "u-admin", email: "admin@fico.demo", full_name: "Ananya Das (Super Admin)", role: "super_admin", district_id: null, language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-15T10:00:00Z" },
  { id: "u-state", email: "state@fico.demo", full_name: "Bikram Bora (State Admin)", role: "state_admin", district_id: null, language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-14T16:20:00Z" },
  { id: "u-do-kamrup", email: "dofficer.kamrup@fico.demo", full_name: "Ritu Kalita (District Officer)", role: "district_officer", district_id: "dist-kamrup", language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-14T11:05:00Z" },
  { id: "u-surv-1", email: "surveyor1@fico.demo", full_name: "Dipankar Gogoi (Surveyor 1)", role: "field_surveyor", district_id: "dist-kamrup", language: "as", is_active: true, mfa_enabled: false, last_login_at: "2026-12-15T07:45:00Z" },
  { id: "u-surv-2", email: "surveyor2@fico.demo", full_name: "Mousumi Nath (Surveyor 2)", role: "field_surveyor", district_id: "dist-nagaon", language: "as", is_active: true, mfa_enabled: false, last_login_at: "2026-12-14T09:30:00Z" },
  { id: "u-verifier", email: "verifier@fico.demo", full_name: "Pranab Sarma (Verifier)", role: "verification_officer", district_id: null, language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-15T08:15:00Z" },
  { id: "u-stat", email: "statistician@fico.demo", full_name: "Dr. Meenakshi Baruah (Statistician)", role: "statistician", district_id: null, language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-13T14:50:00Z" },
  { id: "u-research", email: "researcher@fico.demo", full_name: "Arjun Hazarika (Researcher)", role: "researcher", district_id: null, language: "en", is_active: true, mfa_enabled: false, last_login_at: "2026-12-12T12:10:00Z" },
  { id: "u-farmer", email: "farmer@fico.demo", full_name: "Hemanta Deka (Farmer)", role: "farmer", district_id: "dist-kamrup", language: "as", is_active: true, mfa_enabled: false, last_login_at: "2026-12-15T06:30:00Z" },
];

const DISTRICTS = [
  { id: "dist-kamrup", name: "Kamrup (demo)", code: "KMP", level: "district", is_synthetic: true, centroid: [91.7362, 26.1445] as [number, number] },
  { id: "dist-nagaon", name: "Nagaon (demo)", code: "NGN", level: "district", is_synthetic: true, centroid: [92.6838, 26.348] as [number, number] },
  { id: "dist-dibrugarh", name: "Dibrugarh (demo)", code: "DBR", level: "district", is_synthetic: true, centroid: [94.912, 27.4728] as [number, number] },
];

const SPECIES = [
  { id: "sp-rohu", code: "ROHU", name_english: "Rohu", name_assamese: "ৰৌ", scientific_name: "Labeo rohita" },
  { id: "sp-catla", code: "CATLA", name_english: "Catla", name_assamese: "বাহু", scientific_name: "Labeo catla" },
  { id: "sp-mrigal", code: "MRIGAL", name_english: "Mrigal", name_assamese: "মিৰিকা", scientific_name: "Cirrhinus mrigala" },
  { id: "sp-pangas", code: "PANGAS", name_english: "Pangas", name_assamese: "পাংগাছ", scientific_name: "Pangasianodon hypophthalmus" },
  { id: "sp-grass", code: "GRASS_CARP", name_english: "Grass Carp", name_assamese: "গ্ৰাছ কাৰ্প", scientific_name: "Ctenopharyngodon idella" },
];

const RESOURCES = Array.from({ length: 36 }, (_, idx) => {
  const dist = DISTRICTS[idx % DISTRICTS.length];
  const area = Number((0.18 + (idx % 7) * 0.24).toFixed(2));
  return {
    id: `res-${idx + 1}`,
    resource_code: `ASM-${dist.code}-${String(1001 + idx)}`,
    kind: idx % 4 === 0 ? "tank" : "pond",
    name: `${dist.name.replace(" (demo)", "")} Pond #${idx + 1}`,
    district_id: dist.id,
    district_name: dist.name,
    status: idx % 9 === 0 ? "pending_verification" : "verified",
    latitude: Number((dist.centroid[1] + ((idx % 5) - 2) * 0.045).toFixed(5)),
    longitude: Number((dist.centroid[0] + ((idx % 6) - 2.5) * 0.055).toFixed(5)),
    surface_area_ha: area,
    avg_depth_m: Number((1.6 + (idx % 4) * 0.35).toFixed(1)),
    water_source: idx % 2 === 0 ? "rain_fed" : "river_canal",
    ownership: idx % 3 === 0 ? "community" : "private",
    intensity: idx % 3 === 0 ? "intensive" : idx % 2 === 0 ? "semi_intensive" : "extensive",
    species_json: ["ROHU", "CATLA", "MRIGAL"],
    stocking_density_per_ha: 8500 + (idx % 4) * 1500,
    feed_practice: idx % 2 === 0 ? "supplementary_pellet" : "natural_plus_bran",
    is_synthetic: true,
    updated_at: "2026-12-10T10:00:00Z",
  };
});

const HARVESTS = Array.from({ length: 24 }, (_, idx) => {
  const res = RESOURCES[idx % RESOURCES.length];
  const sp = SPECIES[idx % SPECIES.length];
  const kg = Number((180 + ((idx * 73) % 620)).toFixed(1));
  const methods = ["measured_scale", "farmer_reported", "surveyor_observed", "sample_weighing"];
  const method = methods[idx % methods.length];
  return {
    id: `harv-${idx + 1}`,
    resource_id: res.id,
    event_type: idx % 4 === 0 ? "final" : "partial",
    harvest_date: `2026-11-${String((idx % 28) + 1).padStart(2, "0")}`,
    measurement_method: method,
    status: idx % 5 === 0 ? "flagged" : "verified",
    total_weight_kg: kg,
    total_value_inr: Math.round(kg * 185),
    recorded_via: method === "farmer_reported" ? "farm_app" : "field_app",
    note: idx % 5 === 0 ? "Auto-flagged for yield check" : null,
    lines: [
      {
        id: `hl-${idx + 1}`,
        species_id: sp.id,
        species_name: sp.name_english,
        weight_kg: kg,
        dispositions: [
          { disposition: "market_sale", weight_kg: Number((kg * 0.75).toFixed(1)), price_inr_per_kg: 190 },
          { disposition: "household_consumption", weight_kg: Number((kg * 0.25).toFixed(1)) },
        ],
      },
    ],
  };
});

const EST_RUN = {
  id: "run-demo-2026q4",
  design_id: "des-2026q4",
  domain: "state",
  status: "completed",
  estimator_id: "stratified_srswor_fpc_v1",
  estimator_config: { estimator: "stratified_srswor", fpc: true, nonresponse_reweight: true },
  dataset_hash: "sha256:9f82c4b1e70d3a55c8e12a99",
  frame_version: 1,
  design_version: 1,
  code_version: "1.0.0-demo",
  random_seed: 20260101,
  created_at: "2026-12-12T09:15:00Z",
  finished_at: "2026-12-12T09:15:04Z",
  error: null,
  assumptions: [
    "Stratified simple random sampling without replacement (SRSWOR) with finite population correction.",
    "Respondent-based nonresponse reweighting within strata; variance inflation applied.",
    "Ratio productivity (kg/ha) estimated via linearized combined ratio estimator.",
  ],
  warnings: ["Demonstration run on deterministic synthetic dataset (1,200 frame units, 345 sampled)."],
  result: {
    state_total: {
      estimate_kg: 1060652.5,
      standard_error_kg: 38420.4,
      ci_lower_kg: 985348.5,
      ci_upper_kg: 1135956.5,
      rse_percent: 3.62,
      respondent_n: 244,
      sampled_n: 345,
      responded_n: 244,
      respondency_by_stratum: [
        { stratum: "Kamrup · small", sampled: 60, responded: 46, respondency_rate: 76.7 },
        { stratum: "Kamrup · medium/large", sampled: 55, responded: 42, respondency_rate: 76.4 },
        { stratum: "Nagaon · small", sampled: 60, responded: 41, respondency_rate: 68.3 },
        { stratum: "Nagaon · medium/large", sampled: 55, responded: 39, respondency_rate: 70.9 },
        { stratum: "Dibrugarh · small", sampled: 60, responded: 39, respondency_rate: 65.0 },
        { stratum: "Dibrugarh · medium/large", sampled: 55, responded: 37, respondency_rate: 67.3 },
      ],
    },
    productivity: {
      kg_per_ha: 2410.6,
      se: 88.4,
      ci: [2237.3, 2583.9],
      estimator_id: "linearized_combined_ratio_v1",
    },
    district_domains: {
      "Kamrup (demo)": { estimate_kg: 412300, standard_error_kg: 21400, ci_lower_kg: 370356, ci_upper_kg: 454244, rse_percent: 5.19 },
      "Nagaon (demo)": { estimate_kg: 368950, standard_error_kg: 19800, ci_lower_kg: 330142, ci_upper_kg: 407758, rse_percent: 5.37 },
      "Dibrugarh (demo)": { estimate_kg: 279402.5, standard_error_kg: 16250, ci_lower_kg: 247552.5, ci_upper_kg: 311252.5, rse_percent: 5.82 },
    },
    species_domains: {
      rohu: { estimate_kg: 382000, standard_error_kg: 16400, rse_percent: 4.29 },
      catla: { estimate_kg: 291400, standard_error_kg: 14200, rse_percent: 4.87 },
      mrigal: { estimate_kg: 198200, standard_error_kg: 11100, rse_percent: 5.6 },
      pangas: { estimate_kg: 118500, standard_error_kg: 8900, rse_percent: 7.51 },
      grass_carp: { estimate_kg: 70552.5, standard_error_kg: 6100, rse_percent: 8.65 },
    },
    period: ["2026-10-01", "2026-12-31"],
  },
};

const REPORTS = [
  { id: "rep-1", kind: "state_production", title: "State Aquaculture Production Summary (2026 Q4 Demo)", status: "ready", params: {}, created_at: "2026-12-12T10:00:00Z" },
  { id: "rep-2", kind: "sampling_design", title: "Sampling Design & Inclusion Weights Audit", status: "ready", params: {}, created_at: "2026-12-11T15:30:00Z" },
];

const PUBLICATIONS: {
  id: string;
  title: string;
  description: string;
  status: string;
  run_id: string;
  report_id: string;
  is_public: boolean;
  created_by: string;
  approved_by: string | null;
  published_at: string | null;
}[] = [
  {
    id: "pub-1",
    title: "Assam Pond & Tank Aquaculture Production Estimate — Q4 2026 (Demonstration)",
    description: "Design-based stratified SRSWOR estimate across 3 synthetic demonstration districts with 95% Satterthwaite-t confidence intervals.",
    status: "published",
    run_id: EST_RUN.id,
    report_id: "rep-1",
    is_public: true,
    created_by: "u-stat",
    approved_by: "u-state",
    published_at: "2026-12-13T12:00:00Z",
  },
];

const VERIFICATION_TASKS = [
  {
    id: "vt-1",
    kind: "outlier_yield",
    entity_type: "harvest_event",
    entity_id: "harv-1",
    entity_context: { kg: 785.0, date: "2026-11-18", method: "farmer_reported", resource_code: "ASM-KMP-1003" },
    anomaly_score: 0.91,
    reason: "Reported yield 7,850 kg/ha exceeds stratum upper fence",
    status: "open",
    resolution_note: null,
    reopened_count: 0,
    created_at: "2026-12-14T08:20:00Z",
    resolved_at: null,
  },
  {
    id: "vt-2",
    kind: "gps_drift",
    entity_type: "survey_assignment",
    entity_id: "asgn-2",
    entity_context: { kg: 240.5, date: "2026-11-22", method: "surveyor_observed", resource_code: "ASM-NGN-1008" },
    anomaly_score: 0.78,
    reason: "Visit GPS 185m from registered pond centroid",
    status: "open",
    resolution_note: null,
    reopened_count: 0,
    created_at: "2026-12-14T09:10:00Z",
    resolved_at: null,
  },
  {
    id: "vt-3",
    kind: "random_5pct",
    entity_type: "harvest_event",
    entity_id: "harv-5",
    entity_context: { kg: 312.0, date: "2026-11-12", method: "sample_weighing", resource_code: "ASM-DBR-1012" },
    anomaly_score: 0.12,
    reason: "Random 5% quality audit — verified with weighing slip",
    status: "approved",
    resolution_note: "Weighing slip matched reported total within 2%",
    reopened_count: 0,
    created_at: "2026-12-13T14:00:00Z",
    resolved_at: "2026-12-13T16:10:00Z",
  },
];

const QUESTIONNAIRES = [
  {
    id: "q-harvest-v1",
    name: "Pond Harvest & Disposition Survey",
    kind: "harvest_observation",
    version_no: 1,
    status: "published",
    sections: 2,
    questions: 4,
    definition_json: {
      sections: [
        {
          title: "Pond & effort",
          questions: [
            { id: "q_area", type: "number", label: "Active water spread area", unit: "ha", required: true, min: 0.01, max: 50 },
            { id: "q_method", type: "select", label: "Measurement method", options: ["measured_scale", "farmer_reported", "sample_weighing"], required: true },
          ],
        },
        {
          title: "Harvest output",
          questions: [
            { id: "q_weight", type: "number", label: "Total harvested weight", unit: "kg", required: true, min: 0 },
            { id: "q_notes", type: "text", label: "Field remarks", required: false },
          ],
        },
      ],
    },
    multilingual_json: {},
  },
  {
    id: "q-baseline-v1",
    name: "Baseline Pond Frame Verification",
    kind: "baseline",
    version_no: 1,
    status: "published",
    sections: 1,
    questions: 3,
    definition_json: {
      sections: [
        {
          title: "Resource characteristics",
          questions: [
            { id: "q_owner", type: "select", label: "Ownership type", options: ["private", "community", "leased"], required: true },
            { id: "q_depth", type: "number", label: "Average water depth", unit: "m", required: true, min: 0.2, max: 10 },
            { id: "q_active", type: "boolean", label: "Currently stocked with fish?", required: true },
          ],
        },
      ],
    },
    multilingual_json: {},
  },
];

const ASSIGNMENTS = RESOURCES.slice(0, 12).map((r, i) => ({
  id: `asgn-${i + 1}`,
  status: i < 4 ? "approved" : i < 7 ? "submitted" : i < 10 ? "in_progress" : "assigned",
  resource_id: r.id,
  resource_code: r.resource_code,
  resource_name: r.name,
  district_id: r.district_id,
  surveyor_id: i % 2 === 0 ? "u-surv-1" : "u-surv-2",
  scheduled_for: "2026-12-20",
  visited_on: i < 7 ? "2026-12-12" : null,
  priority: i % 3 === 0 ? "high" : "normal",
  nonresponse_reason: null,
}));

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

  // Auth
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

  // Public & Meta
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
      has_estimate: true,
      period: "2026 Q4 (demo)",
      state: {
        estimate_tonnes: Number((EST_RUN.result.state_total.estimate_kg / 1000).toFixed(1)),
        ci_lower_tonnes: Number((EST_RUN.result.state_total.ci_lower_kg / 1000).toFixed(1)),
        ci_upper_tonnes: Number((EST_RUN.result.state_total.ci_upper_kg / 1000).toFixed(1)),
        rse_percent: EST_RUN.result.state_total.rse_percent,
        productivity_kg_per_ha: EST_RUN.result.productivity.kg_per_ha,
        sample_n: EST_RUN.result.state_total.respondent_n,
      },
      districts: Object.entries(EST_RUN.result.district_domains).map(([domain, v]) => ({
        domain,
        estimate_tonnes: Number((v.estimate_kg / 1000).toFixed(1)),
        ci_lower_tonnes: Number((v.ci_lower_kg / 1000).toFixed(1)),
        ci_upper_tonnes: Number((v.ci_upper_kg / 1000).toFixed(1)),
      })),
      species: Object.entries(EST_RUN.result.species_domains).map(([code, v]) => ({
        code,
        estimate_tonnes: Number((v.estimate_kg / 1000).toFixed(1)),
      })),
      disclosure_note: "Demonstration synthetic statistics. Small domains below 1,000 kg are suppressed.",
      run_reference: EST_RUN.id,
    } as T;
  }
  if (pathname === "/public/publications") {
    return PUBLICATIONS as T;
  }

  // Estimation & Dashboard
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
      state_total: {
        estimate_kg: EST_RUN.result.state_total.estimate_kg,
        standard_error_kg: EST_RUN.result.state_total.standard_error_kg,
        ci_lower_kg: EST_RUN.result.state_total.ci_lower_kg,
        ci_upper_kg: EST_RUN.result.state_total.ci_upper_kg,
        rse_percent: EST_RUN.result.state_total.rse_percent,
        productivity_kg_per_ha: EST_RUN.result.productivity.kg_per_ha,
        sample_n: EST_RUN.result.state_total.respondent_n,
        population_n: 1200,
        period: "2026 Q4 (demo)",
      },
      districts: Object.entries(EST_RUN.result.district_domains).map(([domain, v]) => ({
        domain,
        estimate_kg: v.estimate_kg,
        se_kg: v.standard_error_kg,
        ci_lower_kg: v.ci_lower_kg,
        ci_upper_kg: v.ci_upper_kg,
        rse_percent: v.rse_percent,
      })),
      species: Object.entries(EST_RUN.result.species_domains).map(([code, v]) => ({
        code,
        estimate_kg: v.estimate_kg,
        se_kg: v.standard_error_kg,
        rse_percent: v.rse_percent,
      })),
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
    const q = (params.get("q") || "").toLowerCase();
    const kind = params.get("kind") || "";
    const intensity = params.get("intensity") || "";
    const page = Number(params.get("page") || 1);
    const pageSize = Number(params.get("page_size") || 50);
    const filtered = RESOURCES.filter((r) => {
      if (q && !r.resource_code.toLowerCase().includes(q) && !(r.name || "").toLowerCase().includes(q)) return false;
      if (kind && r.kind !== kind) return false;
      if (intensity && r.intensity !== intensity) return false;
      return true;
    });
    const start = (page - 1) * pageSize;
    return {
      items: filtered.slice(start, start + pageSize),
      total: filtered.length,
      page,
      page_size: pageSize,
      pages: Math.max(1, Math.ceil(filtered.length / pageSize)),
    } as T;
  }
  if (pathname === "/resources" && method === "POST") {
    const created = {
      id: `res-${Date.now()}`,
      resource_code: body.resource_code || `ASM-DEMO-${Math.floor(1000 + Math.random() * 9000)}`,
      kind: body.kind || "pond",
      name: body.name || "New Demo Pond",
      district_id: body.district_id || "dist-kamrup",
      district_name: "Kamrup (demo)",
      status: "verified",
      latitude: Number(body.latitude || 26.1445),
      longitude: Number(body.longitude || 91.7362),
      surface_area_ha: Number(body.surface_area_ha || 0.5),
      avg_depth_m: 1.8,
      water_source: "rain_fed",
      ownership: body.ownership || "private",
      intensity: body.intensity || "semi_intensive",
      species_json: ["ROHU", "CATLA"],
      stocking_density_per_ha: 9000,
      feed_practice: "supplementary_pellet",
      is_synthetic: true,
      updated_at: new Date().toISOString(),
    };
    RESOURCES.unshift(created);
    return created as T;
  }
  if (pathname.startsWith("/resources/") && pathname.endsWith("/verify") && method === "POST") {
    const id = pathname.split("/")[2];
    const found = RESOURCES.find((r) => r.id === id);
    if (found) found.status = "verified";
    return { ok: true } as T;
  }
  if (pathname.startsWith("/resources/")) {
    const id = pathname.split("/")[2];
    const found = RESOURCES.find((r) => r.id === id) || RESOURCES[0];
    return {
      ...found,
      versions: [
        { version_no: 1, action: "created", change_note: "Initial synthetic registration", created_at: found.updated_at, snapshot: found },
      ],
      survey_history: ASSIGNMENTS.filter((a) => a.resource_id === found.id).map((a) => ({
        id: a.id, status: a.status, scheduled_for: a.scheduled_for, visited_on: a.visited_on,
      })),
    } as T;
  }

  // Harvest
  if (pathname === "/harvest" && method === "GET") {
    const methodFilter = params.get("measurement_method") || "";
    const page = Number(params.get("page") || 1);
    const pageSize = Number(params.get("page_size") || 50);
    const filtered = methodFilter ? HARVESTS.filter((h) => h.measurement_method === methodFilter) : HARVESTS;
    const start = (page - 1) * pageSize;
    return {
      items: filtered.slice(start, start + pageSize),
      total: filtered.length,
      page,
      page_size: pageSize,
      pages: Math.max(1, Math.ceil(filtered.length / pageSize)),
    } as T;
  }
  if (pathname === "/harvest" && method === "POST") {
    const kg = Number(body.total_weight_kg || 125);
    const created = {
      id: `harv-${Date.now()}`,
      resource_id: body.resource_id || RESOURCES[0].id,
      event_type: body.event_type || "partial",
      harvest_date: body.harvest_date || new Date().toISOString().slice(0, 10),
      measurement_method: body.measurement_method || "farmer_reported",
      status: "verified",
      total_weight_kg: kg,
      total_value_inr: Math.round(kg * 185),
      recorded_via: "farm_app",
      note: null,
      lines: [
        { id: `hl-${Date.now()}`, species_id: "sp-rohu", species_name: "Rohu", weight_kg: kg, dispositions: [{ disposition: "market_sale", weight_kg: kg }] },
      ],
    };
    HARVESTS.unshift(created);
    return created as T;
  }

  // Frames & Sampling
  if (pathname === "/frames" && method === "GET") {
    return [{ id: "frame-2026q4", name: "Assam Pond & Tank Frame Q4 2026 (demo)", version_no: 1, status: "frozen", resource_count: 1200, frame_hash: "sha256:4a91f0c2" }] as T;
  }
  if (pathname === "/frames" && method === "POST") {
    return { id: `frame-${Date.now()}`, resource_count: 1200 } as T;
  }
  if (pathname.endsWith("/freeze")) {
    return { ok: true, status: "frozen" } as T;
  }
  if (pathname === "/sampling/designs" && method === "GET") {
    return [
      {
        id: "des-2026q4",
        version_no: 1,
        status: "approved",
        cycle_name: "Q4 2026 Production Survey (demo)",
        allocation_method: "proportional",
        random_seed: 20260101,
        selections: 345,
        confidence_level: 0.95,
        nonresponse_allowance_pct: 15,
        created_at: "2026-11-05T00:00:00Z",
      },
    ] as T;
  }
  if (pathname === "/sampling/designs" && method === "POST") {
    return {
      id: "des-2026q4",
      strata: DISTRICTS.map((d) => ({ label: d.name, N_h: 400, n_h: 115 })),
      random_seed: 20260101,
    } as T;
  }
  if (pathname.startsWith("/sampling/designs/")) {
    if (pathname.endsWith("/select")) return { selected: 345 } as T;
    if (pathname.endsWith("/approve")) return { assignments_created: 345 } as T;
    return {
      id: "des-2026q4",
      status: "approved",
      random_seed: 20260101,
      selection_algorithm: "PCG64 SRSWOR",
      design_hash: "sha256:81bd3f92c0a1",
      strata: DISTRICTS.map((d) => ({ label: d.name, population_n: 400, sample_n: 115, is_census: false })),
      selections: RESOURCES.slice(0, 12).map((r, i) => ({
        resource_id: r.id,
        stratum_label: r.district_name,
        inclusion_probability: 0.2875,
        sampling_weight: 3.48,
        rotation_group: `R${(i % 4) + 1}`,
        status: "selected",
      })),
    } as T;
  }

  // Surveys & Questionnaires
  if (pathname === "/surveys/cycles") {
    if (method === "POST") return { id: `cyc-${Date.now()}` } as T;
    return [{ id: "cyc-2026q4", name: "Q4 2026 Production Survey (demo)", reporting_period: "2026-Q4", status: "active", assignments: 345, completed: 244 }] as T;
  }
  if (pathname === "/surveys/assignments" && method === "GET") {
    const statusFilter = params.get("status") || "";
    const filtered = statusFilter ? ASSIGNMENTS.filter((a) => a.status === statusFilter) : ASSIGNMENTS;
    return { items: filtered, total: filtered.length, page: 1, page_size: 300, pages: 1 } as T;
  }
  if (pathname === "/surveys/workload") {
    return [
      { surveyor_id: "u-surv-1", surveyor_name: "Dipankar Gogoi (Surveyor 1)", counts: { assigned: 14, in_progress: 8, submitted: 6, approved: 44, nonresponse: 6 }, total: 78 },
      { surveyor_id: "u-surv-2", surveyor_name: "Mousumi Nath (Surveyor 2)", counts: { assigned: 12, in_progress: 6, submitted: 5, approved: 41, nonresponse: 5 }, total: 69 },
    ] as T;
  }
  if (pathname === "/surveys/questionnaires" && method === "GET") {
    return QUESTIONNAIRES as T;
  }
  if (pathname === "/surveys/questionnaires/validate") {
    return { valid: true, errors: [] } as T;
  }
  if (pathname === "/surveys/questionnaires" && method === "POST") {
    return { id: `q-${Date.now()}` } as T;
  }
  if (pathname.startsWith("/surveys/questionnaires/")) {
    const id = pathname.split("/")[3];
    return (QUESTIONNAIRES.find((q) => q.id === id) || QUESTIONNAIRES[0]) as T;
  }
  if (pathname.startsWith("/surveys/")) {
    return { ok: true } as T;
  }

  // Verification
  if (pathname === "/verification/tasks" && method === "GET") {
    const status = params.get("status") || "";
    const items = status ? VERIFICATION_TASKS.filter((t) => t.status === status) : VERIFICATION_TASKS;
    return { items, total: items.length, page: 1, page_size: 50, pages: 1 } as T;
  }
  if (pathname === "/verification/tasks/generate") {
    return { created: 0 } as T;
  }
  if (pathname.includes("/verification/tasks/") && pathname.endsWith("/resolve")) {
    const id = pathname.split("/")[3];
    const task = VERIFICATION_TASKS.find((t) => t.id === id);
    if (task) {
      task.status = body.decision || "approved";
      task.resolution_note = body.note || "Resolved in demo mode";
      task.resolved_at = new Date().toISOString();
    }
    return { ok: true } as T;
  }

  // Environment
  if (pathname === "/environment/sources") {
    return {
      sources: [
        { key: "open_meteo", name: "Open-Meteo Historical Weather", kind: "reanalysis", license: "CC BY 4.0", requires_credentials: false, spatial_resolution: "~9 km", temporal_resolution: "daily", enabled: true },
        { key: "nasa_power", name: "NASA POWER Agroclimatology", kind: "modelled", license: "Public Domain", requires_credentials: false, spatial_resolution: "0.5° × 0.5°", temporal_resolution: "daily", enabled: true },
      ],
      note: "Demonstration mode displays cached synthetic environment observations.",
    } as T;
  }
  if (pathname.startsWith("/environment/resources/") && pathname.endsWith("/acquire")) {
    return { sources: { open_meteo: { status: "ok", stored: 6 }, nasa_power: { status: "ok", stored: 4 } } } as T;
  }
  if (pathname.startsWith("/environment/resources/")) {
    return {
      observations: [
        { id: "obs-1", variable: "temperature_2m_mean", obs_kind: "modelled", obs_date: "2026-12-10", value: 22.4, unit: "°C", source_key: "open_meteo", quality_flag: "ok", resolution_note: "~9 km grid", fetched_at: "2026-12-12T08:00:00Z" },
        { id: "obs-2", variable: "precipitation_sum", obs_kind: "modelled", obs_date: "2026-12-10", value: 0.0, unit: "mm", source_key: "open_meteo", quality_flag: "ok", resolution_note: "~9 km grid", fetched_at: "2026-12-12T08:00:00Z" },
        { id: "obs-3", variable: "temperature_2m_mean", obs_kind: "modelled", obs_date: "2026-12-11", value: 23.1, unit: "°C", source_key: "nasa_power", quality_flag: "ok", resolution_note: "0.5° grid", fetched_at: "2026-12-12T08:00:00Z" },
      ],
      freshness: {
        temperature_2m_mean: { latest: "2026-12-11", source: "open_meteo", kind: "modelled" },
        precipitation_sum: { latest: "2026-12-10", source: "open_meteo", kind: "modelled" },
      },
    } as T;
  }

  // Intelligence
  if (pathname === "/intelligence/status") {
    return {
      llm_configured: false,
      provider: "deterministic_demo",
      deterministic_fallback: true,
      note: "Running deterministic statistics-backed analytics fallback in client demo mode.",
    } as T;
  }
  if (pathname === "/intelligence/query" && method === "POST") {
    return {
      answer: `Based on the latest demonstration estimation run (${EST_RUN.id}), total estimated production is ${EST_RUN.result.state_total.estimate_kg.toLocaleString()} kg (95% CI: ${EST_RUN.result.state_total.ci_lower_kg.toLocaleString()}–${EST_RUN.result.state_total.ci_upper_kg.toLocaleString()} kg, RSE ${EST_RUN.result.state_total.rse_percent}%). Kamrup leads at 412,300 kg, followed by Nagaon (368,950 kg) and Dibrugarh (279,402.5 kg).`,
      citations: ["estimation_run:run-demo-2026q4", "domain:state", "domain:districts"],
      intent: "production_summary",
      read_only: true,
      provider: "deterministic_demo",
    } as T;
  }

  // Reports & Publications
  if (pathname === "/reports" && method === "GET") return REPORTS as T;
  if (pathname === "/reports/kinds") {
    return [
      { kind: "state_production", title: "State Production Summary" },
      { kind: "district_breakdown", title: "District Breakdown" },
      { kind: "sampling_design", title: "Sampling Design Audit" },
    ] as T;
  }
  if (pathname === "/reports/publications" && method === "GET") return PUBLICATIONS as T;
  if (pathname === "/reports/publications" && method === "POST") {
    const pub = {
      id: `pub-${Date.now()}`,
      title: body.title || "New Demo Publication",
      description: "Generated in client demo mode",
      status: "draft",
      run_id: EST_RUN.id,
      report_id: body.report_id || "rep-1",
      is_public: false,
      created_by: getCurrentDemoUser()?.id || "u-admin",
      approved_by: null,
      published_at: null,
    };
    PUBLICATIONS.unshift(pub);
    return { id: pub.id, status: pub.status } as T;
  }
  if (pathname === "/reports/generate") {
    const rep = { id: `rep-${Date.now()}`, kind: body.kind || "state_production", title: `Generated ${body.kind || "Report"} (demo)`, status: "ready", params: {}, created_at: new Date().toISOString() };
    REPORTS.unshift(rep);
    return { id: rep.id } as T;
  }
  if (pathname.startsWith("/reports/publications/") && pathname.endsWith("/action")) {
    const id = pathname.split("/")[3];
    const pub = PUBLICATIONS.find((p) => p.id === id);
    if (pub) {
      if (body.action === "submit_review") pub.status = "in_review";
      if (body.action === "approve") pub.status = "approved";
      if (body.action === "publish") { pub.status = "published"; pub.is_public = true; pub.published_at = new Date().toISOString(); }
      if (body.action === "withdraw") { pub.status = "withdrawn"; pub.is_public = false; }
    }
    return { ok: true } as T;
  }

  // Sync (Field & Farm offline bundle / outbox)
  if (pathname === "/sync/bundle") {
    return {
      visits: ASSIGNMENTS.slice(0, 6).map((a) => ({
        id: a.id,
        status: a.status,
        scheduled_for: a.scheduled_for,
        resource: { resource_code: a.resource_code, kind: "pond", name: a.resource_name },
      })),
      questionnaires: QUESTIONNAIRES,
      species: SPECIES,
      generated_at: new Date().toISOString(),
    } as T;
  }
  if (pathname === "/sync/observations" && method === "POST") {
    return { accepted: true, status: "synced", server_id: `srv-${Date.now()}` } as T;
  }

  // Admin
  if (pathname === "/admin/users" && method === "GET") {
    const roleFilter = params.get("role");
    return (roleFilter ? DEMO_USERS.filter((u) => u.role === roleFilter) : DEMO_USERS) as T;
  }
  if (pathname === "/admin/users" && method === "POST") {
    const created: DemoUser = {
      id: `u-${Date.now()}`,
      email: body.email || "newuser@fico.demo",
      full_name: body.full_name || "New Demo User",
      role: body.role || "field_surveyor",
      district_id: null,
      language: "en",
      is_active: true,
      mfa_enabled: false,
      last_login_at: null,
    };
    DEMO_USERS.push(created);
    return { id: created.id, temporary_password: DEMO_PASSWORD } as T;
  }
  if (pathname.startsWith("/admin/users/") && method === "PATCH") {
    const id = pathname.split("/")[3];
    const u = DEMO_USERS.find((x) => x.id === id);
    if (u && typeof body.is_active === "boolean") u.is_active = body.is_active;
    return { ok: true } as T;
  }
  if (pathname === "/admin/audit-logs") {
    return [
      { id: "aud-1", actor_id: "u-admin", actor_role: "super_admin", action: "estimation.run.completed", entity_type: "estimation_run", entity_id: EST_RUN.id, detail: { seed: 20260101 }, created_at: "2026-12-12T09:15:04Z" },
      { id: "aud-2", actor_id: "u-state", actor_role: "state_admin", action: "sampling.design.approved", entity_type: "sampling_design", entity_id: "des-2026q4", detail: { selections: 345 }, created_at: "2026-11-05T11:20:00Z" },
    ] as T;
  }
  if (pathname === "/admin/jobs") {
    return [{ id: "job-1", kind: "estimation", status: "completed", attempts: 1, error: null, created_at: "2026-12-12T09:15:00Z" }] as T;
  }
  if (pathname === "/admin/system") {
    return {
      environment: "demo",
      demo_mode: true,
      api_version: "1.0.0-client-demo",
      jobs: { completed: 1, queued: 0, failed: 0 },
      users_total: DEMO_USERS.length,
      imports: [
        { id: "imp-1", kind: "resources_csv", filename: "assam_demo_ponds.csv", total: 1200, imported: 1200, skipped: 0, created_at: "2026-11-01T09:00:00Z" },
      ],
    } as T;
  }

  return {} as T;
}
