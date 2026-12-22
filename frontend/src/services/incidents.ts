export type Incident = {
  id: string;
  latitude: number;
  longitude: number;
  timestamp: string;
  type: string;
  source: string;
  distance_m: number;
};

export type IncidentResult = {
  status: 'ok' | 'partial' | 'unavailable' | 'invalid_query';
  incidents: Incident[];
  source?: { id: string; name: string };
  retrieved_at?: string | null;
  latest_incident_at?: string | null;
  complete?: boolean;
  message: string;
};
