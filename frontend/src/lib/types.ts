export type ModuleKey = 'malaria' | 'fracture' | 'brain-tumor';
export type ReviewStatus = 'unreviewed' | 'agree' | 'disagree' | 'uncertain';

export interface Profile {
  id: string;
  email: string | null;
  fullName: string | null;
  role: string | null;
  institution: string | null;
  preferences: Preferences;
  createdAt: string | null;
}

export interface Preferences {
  viewerBackground?: 'dark' | 'light';
  notifyOnAnalysis?: boolean;
  assistantContext?: boolean;
}

export interface ModelSummary {
  name: string;
  version: string;
  framework: string;
  labels: string[];
  inputSize: [number, number];
  decisionThreshold: number | null;
  supportsGradcam: boolean;
  releasedAt: string | null;
  testMetrics: Record<string, number>;
  objectAssessed?: string | null;
  safetyControls?: string[];
}

export interface ModuleInfo {
  key: ModuleKey;
  title: string;
  modality: string;
  description: string;
  stage: 'live' | 'development';
  labels: string[];
  deployment: { state: 'deployed' | 'not_deployed' | 'error'; error: string | null };
  model: ModelSummary | null;
}

export type OutputStatus = 'result_available' | 'unable_to_assess';

export interface AnalysisSummary {
  id: string;
  reference: string;
  module: ModuleKey;
  status: string;
  outputStatus: OutputStatus;
  predictedLabel: string | null;
  confidence: number | null;
  modelName: string | null;
  modelVersion: string | null;
  reviewStatus: ReviewStatus;
  createdAt: string;
}

export interface Analysis extends AnalysisSummary {
  statusReasons: string[];
  resultText: string | null;
  scoreKind: 'calibrated_probability' | 'model_score';
  objectAssessed: string | null;
  modelCardVersions: Record<string, string | null>;
  probabilities: { label: string; probability: number }[];
  threshold: number | null;
  preprocessing: Record<string, string>;
  processingMs: number | null;
  image: { name: string; size: number; width: number; height: number; mimeType: string } | null;
  imageUrl: string | null;
  gradcamUrl: string | null;
  notes: string | null;
  reviewerComment: string | null;
  updatedAt: string | null;
}

export interface AnalysisPage {
  items: AnalysisSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface DashboardData {
  totalAnalyses: number;
  analysesThisWeek: number;
  byModule: Record<string, number>;
  byLabel: Record<string, number>;
  byReviewStatus: Record<string, number>;
  byOutputStatus?: Record<string, number>;
  daily: { date: string; count: number }[];
  meanConfidence: number | null;
  recent: AnalysisSummary[];
}

export interface Notification {
  id: string;
  kind: string;
  title: string;
  body: string | null;
  link: string | null;
  readAt: string | null;
  createdAt: string;
}

export interface Conversation {
  id: string;
  title: string;
  analysisId: string | null;
  createdAt: string;
  updatedAt: string | null;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
}

/** Subset of backend/app/ml/model_card.py */
export interface ModelCard {
  module: string;
  name: string;
  version: string;
  framework: string;
  labels: string[];
  positive_label: string | null;
  output: string;
  decision_threshold: number;
  preprocessing: {
    input_size: [number, number];
    interpolation: string;
    color_mode: string;
    scale: number;
    mean: number[] | null;
    std: number[] | null;
  };
  gradcam: { target_layer: string } | null;
  task?: string;
  calibration?: { method: string; temperature: number; fitted_on?: string | null } | null;
  abstention?: { low: number; high: number; validation_rate?: number | null } | null;
  ood?: { max_distance: number; method?: string | null } | null;
  quality_gate?: Record<string, unknown> | null;
  wording?: { object_assessed: string; positive: string; negative: string; unable: string } | null;
  preprocessing_version?: string | null;
  threshold_version?: string | null;
  weights_sha256?: string | null;
  dataset: Record<string, string | number | null>;
  training: Record<string, unknown>;
  training_history: { epoch: number; train_loss: number | null; val_loss: number | null; train_accuracy: number | null; val_accuracy: number | null }[];
  validation_metrics: Record<string, number>;
  evaluation: {
    split: string;
    evaluated_at: string | null;
    n_images: number | null;
    n_patients: number | null;
    metrics: Record<string, number>;
    confusion_matrix: { labels: string[]; matrix: number[][] } | null;
    notes: string | null;
  } | null;
  intended_use: string | null;
  limitations: string[];
  released_at: string | null;
}
