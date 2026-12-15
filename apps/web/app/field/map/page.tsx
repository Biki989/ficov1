"use client";
/** Field map: assigned visits plotted from the offline bundle. */
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { Card, EmptyState, Eyebrow, StatusChip } from "@/components/ui";
import { offlineDb } from "@/lib/offline";
import { fmtHa } from "@/lib/format";

type Visit = { id: string; status: string; resource: { resource_code: string; latitude: number; longitude: number; surface_area_ha: number; kind: string } | null };

export default function FieldMapPage() {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapObj = useRef<maplibregl.Map | null>(null);
  const visits = useQuery<Visit[]>({
    queryKey: ["offline-visit-list"],
    queryFn: () => offlineDb.bundleVisits.toArray(),
  });
  const [active, setActive] = useState<Visit | null>(null);

  useEffect(() => {
    if (!mapRef.current || mapObj.current) return;
    const map = new maplibregl.Map({
      container: mapRef.current,
      style: {
        version: 8,
        sources: { osm: { type: "raster", tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"], tileSize: 256, attribution: "© OpenStreetMap contributors" } },
        layers: [{ id: "osm", type: "raster", source: "osm" }],
      },
      center: [92.9, 26.25],
      zoom: 7.5,
    });
    mapObj.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    return () => { map.remove(); mapObj.current = null; };
  }, []);

  useEffect(() => {
    const map = mapObj.current;
    const rows = visits.data || [];
    if (!map || !rows.length) return;
    const fc: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: rows.filter((v) => v.resource).map((v) => ({
        type: "Feature",
        geometry: { type: "Point", coordinates: [v.resource!.longitude, v.resource!.latitude] },
        properties: { id: v.id, code: v.resource!.resource_code, status: v.status },
      })),
    };
    if (!map.getSource("visits")) {
      map.addSource("visits", { type: "geojson", data: fc });
      map.addLayer({
        id: "visit-points", type: "circle", source: "visits",
        paint: {
          "circle-color": ["match", ["get", "status"], "in_progress", "#8A5909", "#C9F45D"],
          "circle-radius": 8, "circle-stroke-width": 2, "circle-stroke-color": "#102D27",
        },
      });
      map.fitBounds(new maplibregl.LngLatBounds().extend([91.3, 25.6]).extend([94.8, 27.0]), { padding: 40 });
    } else {
      (map.getSource("visits") as maplibregl.GeoJSONSource).setData(fc);
    }
    map.on("click", "visit-points", (e) => {
      const f = e.features?.[0];
      if (!f) return;
      const p = f.properties as { id: string };
      setActive(rows.find((v) => v.id === p.id) || null);
    });
  }, [visits.data]);

  return (
    <div className="grid gap-3">
      <Eyebrow>Assigned visits map</Eyebrow>
      <div className="relative h-[400px] rounded-2xl border border-line overflow-hidden">
        <div ref={mapRef} className="absolute inset-0" aria-label="Map of assigned visits" />
      </div>
      {!visits.data?.length ? (
        <EmptyState title="No offline visits" body="Refresh the bundle from the home screen to download your assigned visits for offline mapping." />
      ) : active ? (
        <Card className="!p-4">
          <div className="flex items-center justify-between">
            <span className="font-bold text-[14px]">{active.resource?.resource_code}</span>
            <StatusChip status={active.status} />
          </div>
          <p className="text-[12px] text-muted mt-1">
            {active.resource?.kind} · {fmtHa(active.resource?.surface_area_ha)}
          </p>
          <Link href={`/field/visit/${active.id}`} className="mt-3 inline-block rounded-lg bg-lime text-ink font-bold text-[13px] px-4 py-2.5">
            Open survey form →
          </Link>
        </Card>
      ) : (
        <p className="text-[12px] text-muted px-1">Tap a marker to open the visit.</p>
      )}
    </div>
  );
}
