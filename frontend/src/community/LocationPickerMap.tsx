/**
 * MatsyaAI Community — Lightweight Leaflet Location Picker (Tap map or Capture GPS).
 */

import { useEffect, useRef } from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';

interface Props {
  latitude: number;
  longitude: number;
  onSelect: (lat: number, lon: number, source: 'map_manual') => void;
  height?: number;
  readOnly?: boolean;
}

export function LocationPickerMap({ latitude, longitude, onSelect, height = 240, readOnly = false }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.CircleMarker | null>(null);
  const onSelectRef = useRef(onSelect);
  onSelectRef.current = onSelect;

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;
    const map = L.map(containerRef.current, {
      center: [latitude, longitude],
      zoom: 8,
      minZoom: 6,
      maxZoom: 13,
      attributionControl: true,
    });
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '© OpenStreetMap',
      maxZoom: 18,
    }).addTo(map);

    const marker = L.circleMarker([latitude, longitude], {
      radius: 8,
      color: 'var(--landing)',
      weight: 2,
      fillColor: 'var(--primary)',
      fillOpacity: 0.85,
    }).addTo(map);

    if (!readOnly) {
      map.on('click', (e: L.LeafletMouseEvent) => {
        onSelectRef.current(Number(e.latlng.lat.toFixed(5)), Number(e.latlng.lng.toFixed(5)), 'map_manual');
      });
    }

    mapRef.current = map;
    markerRef.current = marker;
    return () => {
      map.remove();
      mapRef.current = null;
      markerRef.current = null;
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (markerRef.current) {
      markerRef.current.setLatLng([latitude, longitude]);
    }
    if (mapRef.current) {
      mapRef.current.panTo([latitude, longitude], { animate: true });
    }
  }, [latitude, longitude]);

  return (
    <div
      ref={containerRef}
      style={{
        height,
        width: '100%',
        borderRadius: 8,
        border: '1px solid var(--border)',
        overflow: 'hidden',
        zIndex: 1,
      }}
      aria-label="Fishing location selection map"
    />
  );
}
