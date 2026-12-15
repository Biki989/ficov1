"use client";
/** GIS explorer — MapLibre GL with OSM/satellite raster tiles (no API key). */
import maplibregl, { type Map as MlMap } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Card, Chip, Eyebrow, Loading } from "@/components/ui";
import { get } from "@/lib/api";
import { fmtHa, fmtNum } from "@/lib/format";

type Region = { id: string; level: string; name: string; code: string; is_synthetic: boolean; centroid: [number, number] | null };
type Resource = {
  id: string; resource_code: string; kind: string; name: string | null;
  district_id: string; status: string; latitude: number; longitude: number;
  surface_area_ha: number; intensity: string | null; is_synthetic: boolean;
};

const OSM_STYLE: maplibregl.StyleSpecification = {
  version: 8,
  sources: {
    osm: {
      type: "raster",
      tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
      tileSize: 256,
      attribution: "© OpenStreetMap contributors",
      maxzoom: 19,
    },
    satellite: {
      type: "raster",
      tiles: ["https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"],
      tileSize: 256,
      attribution: "Esri, Maxar, Earthstar Geographics",
      maxzoom: 19,
    },
  },
  layers: [
    { id: "bg", type: "background", paint: { "background-color": "#E9EFE6" } },
    { id: "sat", type: "raster", source: "satellite", layout: { visibility: "none" } },
    { id: "osm", type: "raster", source: "osm" },
  ],
};

export default function GisExplorer() {
  const mapRef = useRef<HTMLDivElement>(null);
  const mapObj = useRef<MlMap | null>(null);
  const [basemap, setBasemap] = useState<"osm" | "satellite">("osm");
  const [selected, setSelected] = useState<Resource | null>(null);
  const [ready, setReady] = useState(false);
  const [regions, setRegions] = useState<Region[]>([]);
  const resources = useQuery<Resource[]>({
    queryKey: ["map-resources"],
    queryFn: async () => {
      const page = await get<{ items: Resource[] }>("/resources?page_size=2000&sort=code");
      return page.items;
    },
  });

  useEffect(() => {
    get<Region[]>("/regions?level=district").then(setRegions).catch(() => setRegions([]));
  }, []);

  useEffect(() => {
    if (!mapRef.current || mapObj.current) return;
    const map = new maplibregl.Map({
      container: mapRef.current,
      style: OSM_STYLE,
      center: [92.9, 26.25],
      zoom: 7,
    });
    mapObj.current = map;
    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
    map.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");
    map.on("load", () => setReady(true));
    return () => { map.remove(); mapObj.current = null; };
  }, []);

  // district boundaries
  useEffect(() => {
    const map = mapObj.current;
    if (!map || !ready || !regions.length) return;
    if (!map.getSource("districts")) {
      map.addSource("districts", {
        type: "geojson",
        data: {
          type: "FeatureCollection",
          features: regions.filter((r) => r.is_synthetic).map((r) => ({
            type: "Feature",
            geometry: { type: "Point", coordinates: r.centroid || [0, 0] },
            properties: { name: r.name, code: r.code, synthetic: r.is_synthetic },
          })),
        } as GeoJSON.FeatureCollection,
      });
    }
  }, [regions, ready]);

  // resource points with clustering
  useEffect(() => {
    const map = mapObj.current;
    if (!map || !ready || !resources.data?.length) return;
    const fc: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: resources.data.map((r) => ({
        type: "Feature",
        id: r.id,
        geometry: { type: "Point", coordinates: [r.longitude, r.latitude] },
        properties: {
          code: r.resource_code, kind: r.kind, status: r.status,
          intensity: r.intensity || "unspecified", area: r.surface_area_ha,
          name: r.name || r.resource_code, synthetic: r.is_synthetic,
        },
      })),
    };
    if (!map.getSource("resources")) {
      map.addSource("resources", { type: "geojson", data: fc, cluster: true, clusterRadius: 42, clusterMaxZoom: 11 });
      map.addLayer({
        id: "clusters", type: "circle", source: "resources", filter: ["has", "point_count"],
        paint: {
          "circle-color": ["step", ["get", "point_count"], "#C9F45D", 50, "#9CD244", 200, "#287C5C"],
          "circle-radius": ["step", ["get", "point_count"], 15, 50, 19, 200, 24],
          "circle-stroke-width": 2, "circle-stroke-color": "#102D27",
        },
      });
      map.addLayer({
        id: "cluster-count", type: "symbol", source: "resources", filter: ["has", "point_count"],
        layout: { "text-field": ["get", "point_count_abbreviated"], "text-size": 11 },
        paint: { "text-color": "#102D27" },
      });
      map.addLayer({
        id: "resource-points", type: "circle", source: "resources", filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-color": ["match", ["get", "status"], "verified", "#287C5C", "archived", "#9DB6A8", "#3267E3"],
          "circle-radius": 6, "circle-stroke-width": 1.5, "circle-stroke-color": "#FFFFFF",
        },
      });
    } else {
      (map.getSource("resources") as maplibregl.GeoJSONSource).setData(fc);
    }
    const onClick = (e: { features?: maplibregl.MapGeoJSONFeature[] }) => {
      const f = e.features?.[0];
      if (!f) return;
      const p = f.properties as Record<string, string | number>;
      setSelected({
        id: String(f.id),
        resource_code: String(p.code), kind: String(p.kind), name: String(p.name),
        district_id: "", status: String(p.status), latitude: 0, longitude: 0,
        surface_area_ha: Number(p.area), intensity: String(p.intensity),
        is_synthetic: Boolean(p.synthetic),
      });
    };
    map.on("click", "resource-points", onClick);
    map.on("click", "clusters", (e) => {
      const f = map.queryRenderedFeatures(e.point, { layers: ["clusters"] })[0];
      if (!f) return;
      map.easeTo({ center: (f.geometry as GeoJSON.Point).coordinates as [number, number], zoom: map.getZoom() + 2 });
    });
    map.on("mouseenter", "resource-points", () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", "resource-points", () => { map.getCanvas().style.cursor = ""; });
  }, [resources.data, ready]);

  useEffect(() => {
    const map = mapObj.current;
    if (!map || !ready) return;
    map.setLayoutProperty("osm", "visibility", basemap === "osm" ? "visible" : "none");
    map.setLayoutProperty("sat", "visibility", basemap === "satellite" ? "visible" : "none");
  }, [basemap, ready]);

  return (
    <div>
      <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h1 className="font-display text-[26px] font-bold tracking-tight">GIS explorer</h1>
          <p className="text-muted text-sm mt-1">
            {resources.data ? `${fmtNum(resources.data.length)} registered resources plotted · synthetic demonstration geography` : "Loading resources…"}
          </p>
        </div>
        <div className="flex gap-2">
          {(["osm", "satellite"] as const).map((b) => (
            <button key={b} onClick={() => setBasemap(b)}
              className={`rounded-lg px-3.5 min-h-[40px] text-[13px] font-semibold border transition-colors ${
                basemap === b ? "bg-ink text-white border-ink" : "bg-surface text-ink border-line"}`}>
              {b === "osm" ? "Street" : "Satellite"}
            </button>
          ))}
        </div>
      </div>

      <div className="grid lg:grid-cols-[1fr_320px] gap-4 items-start">
        <div className="relative h-[540px] rounded-2xl border border-line overflow-hidden bg-mist">
          {!ready && <div className="absolute inset-0 grid place-items-center z-10"><Loading label="Loading map…" /></div>}
          <div ref={mapRef} className="absolute inset-0" aria-label="Interactive map of registered ponds and tanks" />
        </div>

        <div className="grid gap-4">
          <Card>
            <Eyebrow>Map legend</Eyebrow>
            <ul className="grid gap-2 mt-3 text-[13px]">
              <li className="flex items-center gap-2"><span className="w-3.5 h-3.5 rounded-full bg-[#3267E3] inline-block" /> Registered</li>
              <li className="flex items-center gap-2"><span className="w-3.5 h-3.5 rounded-full bg-ok inline-block" /> Verified</li>
              <li className="flex items-center gap-2"><span className="w-3.5 h-3.5 rounded-full bg-[#C9F45D] inline-block border border-ink" /> Cluster (count)</li>
              <li className="flex items-center gap-2"><span className="w-5 h-0 border-t-2 border-dashed border-ink inline-block" /> District boundary</li>
            </ul>
            <p className="text-[11px] text-muted mt-3">
              Boundaries and points are synthetic fixtures imported via the documented GeoJSON
              mechanism — no official Assam boundary dataset ships with the demo.
            </p>
          </Card>
          {selected && (
            <Card>
              <div className="flex items-center justify-between">
                <h2 className="font-display font-bold text-[15px]">{selected.name}</h2>
                <Chip tone={selected.status === "verified" ? "green" : "blue"}>{selected.status}</Chip>
              </div>
              <dl className="text-[13px] mt-3 grid gap-1.5">
                <div className="flex justify-between"><dt className="text-muted">Resource ID</dt><dd className="font-semibold">{selected.resource_code}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Type</dt><dd className="font-semibold capitalize">{selected.kind}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Surface area</dt><dd className="font-semibold tabular-nums">{fmtHa(selected.surface_area_ha)}</dd></div>
                <div className="flex justify-between"><dt className="text-muted">Intensity</dt><dd className="font-semibold capitalize">{selected.intensity?.replace(/_/g, " ") || "—"}</dd></div>
              </dl>
              <a href={`/command/resources/${selected.id}`}
                className="mt-3 inline-block text-[13px] font-bold underline underline-offset-4">
                Open full profile →
              </a>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
