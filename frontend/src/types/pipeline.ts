export type StepStatus = "pending" | "running" | "completed" | "failed";

export interface CitationItem {
  chunk_id: string;
  doc_name: string;
  page_number: number;
  score: number;
  text?: string;
  requested_by_domains?: string[];
  source_type?: string;
}

export interface PipelineStep {
  step_number: number;
  step_id: string;
  name: string;
  description: string;
  status: StepStatus;
  started_at?: string;
  duration_ms?: number | null;
  technical_details?: Record<string, unknown>;
  output_summary?: string;
  citations?: CitationItem[];
}

export interface AgentMessage {
  message_id: string;
  analysis_id: string;
  from_agent: string;
  to_agent: string;
  shared_finding: string;
  constraints_shared?: string[];
  timestamp: string;
}

export interface SharedMemoryState {
  analysis_id: string;
  data_source: string;
  baseline_kpis: Record<string, unknown>;
  agent_records: Record<string, unknown>;
  communication_log: AgentMessage[];
}

export interface NegotiationConflict {
  conflict_id: string;
  title: string;
  agents_involved: string[];
  competing_recommendations: Record<string, string>;
  available_alternatives: Array<{ id: string; name: string }>;
  selected_decision: string;
  reason_for_selection: string;
  rejected_alternatives: Array<{ option: string; reason: string }>;
  residual_risks: string[];
}

export interface ConsistencyReport {
  overall_valid: boolean;
  checks: Record<string, boolean>;
  missing_fields: string[];
  discrepancies: string[];
  rejected_citations_filtered: number;
  flagged_issues: string[];
}

export interface PipelineCompletion {
  run_id: string;
  status: string;
  intent: string;
  selected_domains: string[];
  final_answer: string;
  citations: CitationItem[];
  shared_memory: SharedMemoryState | null;
  negotiation_summary: {
    status?: string;
    conflicts?: NegotiationConflict[];
    tradeoffs_identified?: string[];
    agreed_strategy?: string;
    executive_summary?: string;
  } | null;
  ripplemind_projection: Record<string, unknown> | null;
  consistency_report: ConsistencyReport | null;
  completed_at: string;
}

export interface SavedAnalysisRun extends PipelineCompletion {
  prompt: string;
  steps: PipelineStep[];
  created_at: string;
}
