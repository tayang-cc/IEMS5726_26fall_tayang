export type Poi = {
  id: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
  price_cents: number;
  stay_minutes: number;
};
export type Constraints = {
  city: string;
  budget_cents: number;
  start_time: string;
  end_time: string;
  min_stops: number;
  max_stops: number;
  preferences: string[];
  required_ids: string[];
  excluded_ids: string[];
};
export type Trace = {
  source?: string;
  model?: string;
  producer: string;
  run_id?: string;
  task_id?: string;
  final: any;
  termination: string;
  assessment: { valid: boolean; error?: string; plan?: any; validation?: any };
  events: any[];
  generations: any[];
  generated_tokens: number;
  seconds: number;
  repair?: { applied: boolean; original_final: any };
  request?: string;
  constraints?: Constraints;
  weight_sha256?: string;
};
export async function api<T = any>(path: string, body?: any): Promise<T> {
  const response = await fetch(
    "/api" + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  const result = await response.json();
  if (!response.ok)
    throw new Error(
      typeof result.detail === "string"
        ? result.detail
        : JSON.stringify(result.detail ?? result),
    );
  return result;
}
export const money = (value: number) =>
  new Intl.NumberFormat("en", {
    style: "currency",
    currency: "CNY",
    maximumFractionDigits: 2,
  }).format(value / 100);
