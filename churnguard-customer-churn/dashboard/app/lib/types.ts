export type RiskSegment = "Baixo risco" | "Médio risco" | "Alto risco";

export type PriorityCustomer = {
  retention_priority_rank: number;
  customer_id: string;
  risk_segment: RiskSegment;
  churn_probability: number;
  campaign_tier: string;
  recommended_action: string;
  contract: string;
  tenure: number;
  monthly_charges: number;
  total_charges: number;
  payment_method: string;
  internet_service: string;
  tech_support: string;
  online_security: string;
  total_services: number;
  is_new_customer: number;
  is_month_to_month: number;
  uses_electronic_check: number;
};

export type CohortCustomer = {
  customer_id: string;
  customer_status: string;
  churn_probability: number;
  risk_segment: RiskSegment;
  contract: string;
  tenure: number;
  tenure_band: string;
  monthly_charges: number;
  payment_method: string;
  internet_service: string;
  tech_support: string;
  online_security: string;
  total_services: number;
};

export type FeatureImportance = {
  rank: number;
  feature: string;
  importance_mean: number;
  importance_std: number;
};

export type CalibrationBin = {
  bin: number;
  customers: number;
  probability_min: number;
  probability_max: number;
  average_probability: number;
  observed_churn_rate: number;
  absolute_gap: number;
};

export type HoldoutPrediction = {
  actual: number;
  probability: number;
};

export type DistributionProfile = {
  proportions: Record<string, number>;
};

export type NumericProfile = DistributionProfile & {
  cut_points: number[];
};

export type CategoricalProfile = DistributionProfile & {
  categories: string[];
};

export type MonitoringBaseline = {
  reference_rows: number;
  feature_order: string[];
  numeric_features: string[];
  categorical_features: string[];
  numeric_profiles: Record<string, NumericProfile>;
  categorical_profiles: Record<string, CategoricalProfile>;
  psi_thresholds: {
    stable_below: number;
    critical_at_or_above: number;
  };
};

export type DashboardData = {
  project: {
    name: string;
    subtitle: string;
    data_source: string;
    model: string;
    customers_total: number;
    active_customers: number;
  };
  risk: {
    thresholds: {
      medium_risk_minimum: number;
      high_risk_minimum: number;
    };
    active_low_risk: number;
    active_medium_risk: number;
    active_high_risk: number;
    retention_priority_customers: number;
    active_high_risk_monthly_charges_exposure: number;
  };
  evaluation: {
    threshold_selection: {
      selected_threshold: number;
      target_recall: number;
    };
    holdout_metrics: Record<string, Record<string, number | string>>;
  };
  diagnostics: {
    calibration: {
      brier_score: number;
      log_loss: number;
      expected_calibration_error: number;
      maximum_calibration_error: number;
      average_probability: number;
      observed_churn_rate: number;
    };
  };
  business_case: {
    assumptions: {
      retention_success_rate: number;
      gross_margin_rate: number;
      value_horizon_months: number;
      contact_cost: number;
      pilot_capacity: number;
    };
    scenario_net_value_total: number;
    scenario_contact_cost_total: number;
    pilot_customers: number;
  };
  experiment: {
    parameters: {
      baseline_churn_rate: number;
      minimum_detectable_reduction: number;
      alpha: number;
      power: number;
      expected_attrition: number;
      eligible_customers: number;
    };
    sample_size_per_group: number;
    total_sample_size: number;
  };
  monitoring_baseline: MonitoringBaseline;
  priority_customers: PriorityCustomer[];
  cohort_customers: CohortCustomer[];
  feature_importance: FeatureImportance[];
  calibration: CalibrationBin[];
  model_comparison: Array<Record<string, number | string>>;
  segment_summary: Array<Record<string, number | string>>;
  holdout_predictions: HoldoutPrediction[];
  data_contract: {
    priority_rows: number;
    cohort_rows: number;
    holdout_rows: number;
    feature_count: number;
    historical_scoring: string;
    financial_values: string;
  };
};

export type ThresholdMetrics = {
  threshold: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  specificity: number;
  flagged: number;
  flaggedRate: number;
  truePositives: number;
  trueNegatives: number;
  falsePositives: number;
  falseNegatives: number;
};

export type DriftResult = {
  feature: string;
  featureType: "Numérica" | "Categórica";
  psi: number;
  status: "Estável" | "Atenção" | "Crítico";
};
