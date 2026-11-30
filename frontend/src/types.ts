export interface User { id: number; email: string; role: string; region_id: number | null; branch_id: number | null }
export interface Branch { id: number; index: string; name: string; region_id: number; city: string; address: string; area: number | null; floors: number | null; branch_type_id: number | null; work_hours: string | null; responsible_person: string | null }
export interface Meter { id: number; branch_id: number; resource_type_id: number; serial_number: string; initial_reading: number | null; next_verification_date: string | null; status: string }
export interface Reading { id: number; meter_id: number; reading_date: string; value: number; consumption: number | null; cost: number | null; tariff_missing: boolean }
export interface Work { id: number; branch_id: number; title: string; planned_date: string; status: string; equipment_id?: number | null; work_type_id: number; description?: string | null }
export interface History { id: number; old_status: string | null; new_status: string; comment: string | null; changed_at: string }
export interface Overview { branch_count: number; cost_rub: string | null; cost_rows_missing: number; anomaly_count: number; overdue_work_count: number; potential_savings_rub: string | null; savings_unestimated_count: number }
export interface Comparison { branch_id: number; branch_name: string; resource_type_id: number; unit: string; consumption: string | null; cost_rub: string | null; per_m2: string | null; per_visitor: string | null; complete: boolean }
export interface Anomaly { branch_id: number; branch_name: string; resource_type_id: number; unit: string; period_start: string; actual: string | null; baseline: string | null; deviation_pct: string | null; status: string; method: string | null }
export interface Recommendation { branch_id: number; resource_type_id: number; possible_cause: string; action: string; potential_savings_rub: string | null; basis: { related_open_work_ids: number[]; comparison_method: string | null } }
export interface AgentAnswer { answer: string; model: string; source_counts: Record<string, number>; truncated: Record<string, boolean> }
export interface List<T> { items: T[]; total: number }
