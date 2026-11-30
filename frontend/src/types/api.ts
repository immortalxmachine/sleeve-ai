// Mirrors backend/app/schemas/models.py

export interface ClassScore {
  class_name: string;
  class_id: number | null;
  confidence: number;
}

export interface PredictionResult {
  id: string;
  created_at: string;
  original_name: string;
  image_url: string;
  image_width: number;
  image_height: number;
  task: "classification";
  top_class: string | null;
  confidence: number | null;
  low_confidence: boolean;
  predictions: ClassScore[];
  model_id: string | null;
  model_version: string;
  inference_time_ms: number | null;
  processing_time_ms: number;
}

export interface HistoryPage {
  items: PredictionResult[];
  total: number;
}

export interface HealthResponse {
  status: string;
  version: string;
  roboflow_configured: boolean;
  missing_config: string[];
}

export interface ModelVersionInfo {
  id: string;
  name: string;
  images: number | null;
  splits: Record<string, number> | null;
}

export type InferenceProvider = "roboflow" | "local";

export interface SplitMetrics {
  n: number;
  accuracy: number;
  balanced_accuracy: number;
  mean_top_conf: number;
  /** class name -> "correct/total", e.g. "41/50" */
  per_class: Record<string, string>;
}

export interface ModelStatus {
  provider: InferenceProvider;
  model_id: string | null;
  /** Local provider only, e.g. "facebook/dinov2-base". */
  backbone: string | null;
  /** Local provider only. */
  trained_at: string | null;
  /** Local provider only; keys like "val", "test_user", "test_fashionpedia". */
  model_metrics: Record<string, SplitMetrics | null> | null;
  /** Local provider only; human-readable data sources. */
  training_data: string[] | null;
  configured: boolean;
  reachable: boolean;
  authenticated: boolean;
  workspace: string | null;
  project: string | null;
  project_name: string | null;
  task_type: string | null;
  multilabel: boolean | null;
  model_version: string | null;
  version_exists: boolean | null;
  versions: ModelVersionInfo[];
  classes: string[];
  class_counts: Record<string, number>;
  dataset_images: number | null;
  inference_endpoint: string | null;
  last_successful_inference: string | null;
  error: string | null;
}

export interface ConnectionTestResult {
  ok: boolean;
  model_id: string | null;
  latency_ms: number | null;
  error: string | null;
}

export interface StatsResponse {
  total_predictions: number;
  average_confidence: number | null;
  low_confidence_count: number;
  by_class: { class_name: string; count: number }[];
  recent: PredictionResult[];
}
