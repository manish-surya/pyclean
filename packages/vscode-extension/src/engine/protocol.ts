/**
 * Types for the JSON protocol between the VS Code extension
 * and the PyClean Core Engine (pyclean --json).
 */

export type DiagnosticSeverity = 'error' | 'warning' | 'info' | 'hint';

export interface EngineFix {
  description: string;
  patch: string | null;
  is_safe: boolean;
  is_auto_fixable: boolean;
}

export interface EngineDiagnostic {
  rule: string;
  severity: DiagnosticSeverity;
  message: string;
  file: string | null;
  line: number | null;
  col: number | null;
  end_line: number | null;
  end_col: number | null;
  fix: EngineFix | null;
  tool: string;
  url: string | null;
}

export interface EngineStats {
  files?: number;
  issues_found?: number;
  issues_fixed?: number;
  duration_ms?: number;
  changed?: number;
}

export interface EngineResult {
  version: string;
  command: string;
  status: 'success' | 'error' | 'warning';
  target: string | null;
  diagnostics: EngineDiagnostic[];
  formatted_code: string | null;
  original_code: string | null;
  stats: EngineStats;
  error: string | null;
}

export interface EngineBatchResult {
  version: string;
  command: string;
  status: 'success' | 'error' | 'warning';
  results: EngineResult[];
  stats: EngineStats;
}
