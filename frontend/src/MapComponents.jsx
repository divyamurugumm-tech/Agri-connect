import React from 'react';
import {
  MapContainer,
  TileLayer,
  CircleMarker,
  Popup,
  Polyline,
  Tooltip,
  useMapEvents,
} from 'react-leaflet';

export const TN_PRESETS = [
  { name: 'Avadi', lat: 13.1143, lon: 80.097 },
  { name: 'Poonamallee', lat: 13.0473, lon: 80.0945 },
  { name: 'Tiruvallur', lat: 13.1438, lon: 79.9089 },
  { name: 'Ambattur', lat: 13.1143, lon: 80.1548 },
  { name: 'Thiruninravur', lat: 13.118, lon: 80.025 },
  { name: 'Kanchipuram', lat: 12.8342, lon: 79.7036 },
  { name: 'Chengalpattu', lat: 12.6819, lon: 79.9888 },
  { name: 'Vellore', lat: 12.9165, lon: 79.1325 },
];

function ClickHandler({ onSelect }) {
  useMapEvents({
    click(e) {
      onSelect(Number(e.latlng.lat.toFixed(4)), Number(e.latlng.lng.toFixed(4)));
    },
  });
  return null;
}

export function LocationPickerMap({ latitude, longitude, onChange }) {
  const lat = Number(latitude) || 13.1143;
  const lon = Number(longitude) || 80.097;

  return (
    <div>
      <div className="preset-row">
        {TN_PRESETS.map((p) => (
          <button
            key={p.name}
            type="button"
            className="chip-btn"
            onClick={() => onChange(p.lat, p.lon, p.name)}
          >
            {p.name}
          </button>
        ))}
      </div>
      <div className="leaflet-box" style={{ height: '240px' }}>
        <MapContainer
          center={[lat, lon]}
          zoom={10}
          style={{ height: '100%', width: '100%' }}
        >
          <TileLayer
            attribution="&copy; OpenStreetMap contributors"
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <ClickHandler onSelect={(newLat, newLon) => onChange(newLat, newLon)} />
          <CircleMarker
            center={[lat, lon]}
            radius={10}
            pathOptions={{
              color: '#1b5e20',
              fillColor: '#43a047',
              fillOpacity: 0.85,
              weight: 3,
            }}
          >
            <Popup>
              Selected Location: {lat}, {lon}
            </Popup>
          </CircleMarker>
        </MapContainer>
      </div>
      <small style={{ color: '#52606d' }}>
        Click anywhere on the map or pick a Tamil Nadu town above to set GPS coordinates.
      </small>
    </div>
  );
}

export function NetworkMap({ mapData, showAiMatches }) {
  const farmers = mapData?.farmers || [];
  const buyers = mapData?.buyers || [];
  const allPairs = mapData?.pairs || [];
  const visiblePairs = showAiMatches
    ? allPairs
    : allPairs.filter((p) => p.type === 'order');

  return (
    <div className="leaflet-box" style={{ height: '500px' }}>
      <MapContainer
        center={[13.02, 79.88]}
        zoom={9}
        style={{ height: '100%', width: '100%' }}
      >
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {visiblePairs.map((pair) => (
          <Polyline
            key={pair.id}
            positions={[
              [pair.farmer_lat, pair.farmer_lon],
              [pair.buyer_lat, pair.buyer_lon],
            ]}
            pathOptions={{
              color: pair.type === 'order' ? '#2e7d32' : '#1565c0',
              weight: pair.type === 'order' ? 3.5 : 2,
              dashArray: pair.type === 'order' ? undefined : '6 6',
              opacity: 0.82,
            }}
          >
            <Tooltip sticky>
              <strong>{pair.distance_km} km</strong> — {pair.product_name} ({pair.quantity_kg} kg)
              <br />
              {pair.farmer_name} → {pair.buyer_name} [{pair.status}]
            </Tooltip>
          </Polyline>
        ))}

        {farmers.map((f) => (
          <CircleMarker
            key={`f-${f.id}`}
            center={[f.latitude, f.longitude]}
            radius={8}
            pathOptions={{
              color: '#1b5e20',
              fillColor: '#2e7d32',
              fillOpacity: 0.9,
              weight: 2,
            }}
          >
            <Popup>
              <strong>🌾 Farmer: {f.name}</strong>
              <br />
              Location: {f.village_city}
              <br />
              Listings ({f.listing_count}): {f.products || 'None'}
            </Popup>
          </CircleMarker>
        ))}

        {buyers.map((b) => (
          <CircleMarker
            key={`b-${b.id}`}
            center={[b.latitude, b.longitude]}
            radius={9}
            pathOptions={{
              color: '#0d47a1',
              fillColor: '#1976d2',
              fillOpacity: 0.9,
              weight: 2,
            }}
          >
            <Popup>
              <strong>🛒 Buyer: {b.name}</strong>
              <br />
              Location: {b.village_city}
              <br />
              Requirements ({b.requirement_count}): {b.needs || 'None'}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
