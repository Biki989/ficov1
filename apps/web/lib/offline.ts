/** Offline layer: IndexedDB outbox via Dexie with idempotency keys,
 * status tracking, retry and conflict states (mandate §9). */
"use client";

import Dexie, { type Table } from "dexie";
import { API_URL, api } from "./api";
import { uid } from "./format";

export type OutboxStatus =
  | "saved_locally"
  | "pending"
  | "uploading"
  | "synced"
  | "conflict"
  | "rejected";

export type OutboxItem = {
  client_uid: string;
  entity_type: "survey_response" | "harvest_event" | "nonresponse" | "stocking" | "feeding";
  payload: unknown;
  revision: number;
  status: OutboxStatus;
  attempts: number;
  last_error?: string;
  created_at: string;
  synced_at?: string;
  result_entity_id?: string;
};

export type DraftVisit = {
  visit_id: string;
  resource_code: string;
  answers: Record<string, unknown>;
  step: number;
  updated_at: string;
};

export type BundleVisit = {
  id: string;
  status: string;
  resource_id: string;
  cycle_id: string;
  scheduled_for: string | null;
  resource: {
    id: string;
    resource_code: string;
    kind: string;
    name: string | null;
    latitude: number;
    longitude: number;
    surface_area_ha: number;
    intensity: string | null;
    species_json: string[];
  } | null;
  sampling?: { inclusion_probability: number; sampling_weight: number; stratum_label: string } | null;
};

class FicoOffline extends Dexie {
  outbox!: Table<OutboxItem, string>;
  bundleVisits!: Table<BundleVisit, string>;
  drafts!: Table<DraftVisit, string>;

  constructor() {
    super("fico-field");
    this.version(1).stores({
      outbox: "client_uid, entity_type, status, created_at",
      bundleVisits: "id, status, scheduled_for",
      drafts: "visit_id, updated_at",
    });
  }
}

export const offlineDb = new FicoOffline();

export async function queueForSync(
  entity_type: OutboxItem["entity_type"],
  payload: unknown,
): Promise<OutboxItem> {
  const item: OutboxItem = {
    client_uid: uid(),
    entity_type,
    payload,
    revision: 1,
    status: "pending",
    attempts: 0,
    created_at: new Date().toISOString(),
  };
  await offlineDb.outbox.add(item);
  return item;
}

/** One synchronisation pass: submits pending items with exponential backoff
 * tracking. Network errors keep items pending; server rejections are marked
 * so the surveyor can fix them (nothing is silently dropped). */
export async function syncOutbox(): Promise<{ sent: number; failed: number }> {
  const pending = await offlineDb.outbox
    .where("status")
    .anyOf(["pending", "conflict"])
    .toArray();
  let sent = 0;
  let failed = 0;
  for (const item of pending) {
    // exponential backoff: 4s, 8s, 16s … capped at 60s
    if (item.attempts > 0) {
      const waitMs = Math.min(4000 * 2 ** (item.attempts - 1), 60000);
      const since = Date.now() - new Date(item.created_at).getTime();
      if (since < waitMs && item.status !== "conflict") continue;
    }
    await offlineDb.outbox.update(item.client_uid, { status: "uploading" });
    try {
      const resp = await api<{ status: string; entity_id?: string; duplicate?: boolean }>(
        "/sync/observations",
        {
          method: "POST",
          body: JSON.stringify({
            client_uid: item.client_uid,
            entity_type: item.entity_type,
            payload: item.payload,
            revision: item.revision,
          }),
        },
      );
      await offlineDb.outbox.update(item.client_uid, {
        status: "synced",
        synced_at: new Date().toISOString(),
        result_entity_id: resp.entity_id,
        last_error: undefined,
      });
      sent += 1;
    } catch (err) {
      const code = (err as { code?: string; status?: number }).code;
      const status = (err as { status?: number }).status;
      failed += 1;
      if (status === 409) {
        await offlineDb.outbox.update(item.client_uid, {
          status: "conflict",
          last_error: "The server has a different version of this record.",
        });
      } else if (status === 422 || code === "VALIDATION") {
        await offlineDb.outbox.update(item.client_uid, {
          status: "rejected",
          last_error: (err as Error).message,
        });
      } else {
        await offlineDb.outbox.update(item.client_uid, {
          status: "pending",
          attempts: item.attempts + 1,
          last_error: (err as Error).message,
        });
      }
    }
  }
  return { sent, failed };
}

export function statusLabel(status: OutboxStatus): string {
  switch (status) {
    case "saved_locally":
    case "pending":
      return "Saved locally";
    case "uploading":
      return "Uploading…";
    case "synced":
      return "Synced";
    case "conflict":
      return "Conflict — needs review";
    case "rejected":
      return "Submission rejected";
  }
}

/** Download the offline bundle for the signed-in surveyor. */
export async function downloadBundle(): Promise<number> {
  const bundle = await api<{
    visits: BundleVisit[];
    generated_at: string;
    expires_hours: number;
  }>("/sync/bundle", { method: "POST", body: JSON.stringify({}) });
  await offlineDb.bundleVisits.clear();
  await offlineDb.bundleVisits.bulkAdd(bundle.visits);
  return bundle.visits.length;
}
