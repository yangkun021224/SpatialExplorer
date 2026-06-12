"""Strict Agent runtime planning contracts.

This package is intentionally dry-run first. It defines the planning and
evidence boundaries needed before wiring long-running tool execution.
"""

from spatial_explorer.agent_runtime.taxonomy import (
    CORE8_FUNCTIONS,
    PRIMARY_RANKING_FUNCTIONS,
    canonical_function,
    registry_category_for_function,
    runtime_skill_for_function,
)
from spatial_explorer.agent_runtime.task_contract import (
    AgentRuntimeDryRunPlan,
    CandidateToolPlan,
    FunctionTaskContract,
    MetricTarget,
    RequiredArtifact,
)
from spatial_explorer.agent_runtime.artifact_validators import (
    ArtifactValidationResult,
    ArtifactValidatorSpec,
    validate_artifact_file,
    validate_command_artifacts,
    validator_spec,
)
from spatial_explorer.agent_runtime.resource_readiness import (
    AgentRuntimeReadinessReport,
    ResourceCheck,
    TaskReadiness,
    build_readiness_report,
)
from spatial_explorer.agent_runtime.execution_manifest import (
    AgentRuntimeExecutionManifest,
    PlannedCommand,
    PlannedInput,
    TaskExecutionManifest,
    build_execution_manifest,
)
from spatial_explorer.agent_runtime.execution_inputs import (
    ExcludedResource,
    ExecutionInput,
    ExecutionInputResolution,
    resolve_execution_inputs,
)
from spatial_explorer.agent_runtime.scoring_arbitration_gate import (
    AgentRuntimeScoringArbitrationGate,
    ArbitrationRule,
    ClaimGate,
    ClaimGateRequirement,
    MetricScoringSpec,
    ScoringCandidate,
    TaskScoringGate,
    build_scoring_arbitration_gate,
)
from spatial_explorer.agent_runtime.consistency_audit import (
    AgentRuntimeConsistencyAudit,
    ConsistencyIssue,
    TaskConsistencyAudit,
    build_runtime_consistency_audit,
)
from spatial_explorer.agent_runtime.preflight_gate import (
    AgentRuntimeRealRunPreflightGate,
    PreflightBlocker,
    TaskPreflightGate,
    build_real_run_preflight_gate,
)
from spatial_explorer.agent_runtime.input_gap_report import (
    AgentRuntimeInputGapReport,
    InputGapTask,
    build_input_gap_report,
)
from spatial_explorer.agent_runtime.cci_input_preparation import (
    AgentRuntimeCciInputPreparationReport,
    CciCsvProbe,
    PreparedCciH5ad,
    build_cci_input_preparation_report,
    prepare_cci_csv_to_h5ad,
)
from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION,
    AgentRuntimeCciMultisliceInputContract,
    CciMultisliceTaskInput,
    CciSliceInput,
    build_cci_multislice_input_contract,
)
from spatial_explorer.agent_runtime.cci_multislice_runner_plan import (
    CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION,
    AgentRuntimeCciMultisliceRunnerPlan,
    CciMultislicePlannedCommand,
    CciMultisliceRunnerTaskPlan,
    CciMultisliceSubjob,
    build_cci_multislice_runner_plan,
)
from spatial_explorer.agent_runtime.sdd_multislice_inputs import (
    AgentRuntimeSddMultisliceInputContract,
    SddMultisliceTaskInput,
    SddSampleGroupInput,
    SddSliceInput,
    build_sdd_multislice_input_contract,
)
from spatial_explorer.agent_runtime.sdd_multislice_runner_plan import (
    AgentRuntimeSddMultisliceRunnerPlan,
    SddMultislicePlannedCommand,
    SddMultisliceRunnerTaskPlan,
    SddMultisliceSubjob,
    build_sdd_multislice_runner_plan,
)
from spatial_explorer.agent_runtime.sdd_truth_export import (
    SDD_TRUTH_EXPORT_SCHEMA_VERSION,
    AgentRuntimeSddTruthExportReport,
    SddTruthExportSubjob,
    SddTruthExportTask,
    build_sdd_truth_export_report,
)
from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION,
    Core8FunctionBlueprint,
    Core8PipelineBlueprint,
    Core8PipelineResources,
    Core8SelectedTool,
    build_core8_pipeline_blueprint,
    build_core8_pipeline_steps,
)
from spatial_explorer.agent_runtime.core8_pipeline_consistency import (
    CORE8_PIPELINE_CONSISTENCY_SCHEMA_VERSION,
    Core8PipelineConsistencyAudit,
    Core8PipelineConsistencyIssue,
    Core8PipelineFunctionAudit,
    build_core8_pipeline_consistency_audit,
)
from spatial_explorer.agent_runtime.core8_runtime_coverage import (
    CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION,
    Core8RuntimeCoverageAudit,
    Core8RuntimeCoverageFunction,
    build_core8_runtime_coverage_audit,
)
from spatial_explorer.agent_runtime.scorer_preflight import (
    AgentRuntimeScorerPreflightReport,
    MetricSupportCheck,
    TaskScorerPreflight,
    build_scorer_preflight_report,
)
from spatial_explorer.agent_runtime.scorer_dispatch import (
    ScorerDispatchResult,
    score_command_outputs,
)
from spatial_explorer.agent_runtime.leaderboard_scope import (
    ACTIVE_LEADERBOARD_IDS,
    ALL_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_IDS,
    EXCLUDED_LEADERBOARD_REASONS,
    LEADERBOARD_SCOPES,
    LeaderboardScope,
    active_leaderboard_count,
    all_leaderboard_count,
    is_active_leaderboard,
)
from spatial_explorer.agent_runtime.leaderboard9_dataset_metric_audit import (
    LEADERBOARD9_DATASET_METRIC_AUDIT_SCHEMA_VERSION,
    build_leaderboard9_dataset_metric_audit,
    render_leaderboard9_dataset_metric_audit_markdown,
)
from spatial_explorer.agent_runtime.active9_status_report import (
    ACTIVE9_STATUS_REPORT_SCHEMA_VERSION,
    build_active9_status_report,
    render_active9_status_report_markdown,
)
from spatial_explorer.agent_runtime.representative_topn_package import (
    DEFAULT_REPRESENTATIVE_LEADERBOARD_IDS,
    DEFAULT_REPRESENTATIVE_OUTPUT_ROOT,
    REPRESENTATIVE_TOPN_PACKAGE_SCHEMA_VERSION,
    RepresentativeTopNPackage,
    build_representative_topn_package,
)
from spatial_explorer.agent_runtime.representative_topn_status_report import (
    REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION,
    build_representative_topn_status_report,
    render_representative_topn_status_report_markdown,
)
from spatial_explorer.agent_runtime.postrun_claim_gate import (
    POSTRUN_CLAIM_GATE_SCHEMA_VERSION,
    build_postrun_claim_gate,
)
from spatial_explorer.agent_runtime.postrun_rearbitration import (
    POSTRUN_REARBITRATION_SCHEMA_VERSION,
    re_arbitrate_postrun_execution,
)
from spatial_explorer.agent_runtime.scored_candidate_arbitration import (
    SCORED_CANDIDATE_ARBITRATION_SCHEMA_VERSION,
    arbitrate_scored_candidates,
)
from spatial_explorer.agent_runtime.scored_candidate_records import (
    build_scored_candidate_record,
)
from spatial_explorer.agent_runtime.executor import (
    POSTRUN_EXECUTION_SCHEMA_VERSION,
    run_agent_runtime_executor,
)
from spatial_explorer.agent_runtime.selection_policy import (
    AgentRuntimeSelectionReport,
    SelectionCandidate,
    TaskSelectionReport,
    build_selection_report,
    select_candidate_tools,
)
from spatial_explorer.agent_runtime.selection_capability_audit import (
    SELECTION_CAPABILITY_AUDIT_SCHEMA_VERSION,
    SelectionCapabilityAudit,
    SelectionCapabilityFunctionAudit,
    build_selection_capability_audit,
)
from spatial_explorer.agent_runtime.selection_shadow_ranking import (
    SELECTION_SHADOW_RANKING_SCHEMA_VERSION,
    SelectionShadowRankingReport,
    ShadowCandidate,
    ShadowExcludedCandidate,
    TaskShadowRanking,
    build_selection_shadow_ranking_report,
)
from spatial_explorer.agent_runtime.selection_handoff_gate import (
    SELECTION_HANDOFF_GATE_SCHEMA_VERSION,
    SelectionHandoffGate,
    SelectionHandoffIssue,
    SelectionHandoffTask,
    build_selection_handoff_gate,
)
from spatial_explorer.agent_runtime.selection_handoff_review import (
    SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION,
    SelectionHandoffChangedTaskReview,
    SelectionHandoffReview,
    build_selection_handoff_review,
)
from spatial_explorer.agent_runtime.selection_hybrid_preview import (
    DEFAULT_DATA_FEATURE_RANK_WEIGHT,
    DEFAULT_STATIC_RANK_WEIGHT,
    SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION,
    HybridPreviewCandidate,
    HybridPreviewTask,
    SelectionHybridPreview,
    build_selection_hybrid_preview,
)
from spatial_explorer.agent_runtime.selection_hybrid_policy_contract import (
    SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION,
    HybridPolicyGate,
    SelectionHybridPolicyContract,
    build_selection_hybrid_policy_contract,
)
from spatial_explorer.agent_runtime.selection_hybrid_policy_spec import (
    SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION,
    HybridPolicySpecIssue,
    SelectionHybridPolicySpec,
    build_selection_hybrid_policy_spec,
)
from spatial_explorer.agent_runtime.llm_selection_evidence import (
    LLM_SELECTION_EVIDENCE_SCHEMA_VERSION,
    build_llm_selection_evidence,
    build_llm_selection_prompt,
    build_llm_selection_record,
    build_llm_selection_tasks,
)
from spatial_explorer.agent_runtime.llm_selection_feedback_report import (
    LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION,
    build_llm_selection_feedback_report,
    write_llm_selection_feedback_report,
)
from spatial_explorer.agent_runtime.llm_ranking_overlay import (
    LLM_RANKING_OVERLAY_SCHEMA_VERSION,
    apply_llm_ranking_overlay,
)
from spatial_explorer.agent_runtime.artifact_dependency_audit import (
    ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION,
    AgentRuntimeArtifactDependencyAudit,
    ArtifactDependencyIssue,
    ArtifactDependencyRecord,
    build_artifact_dependency_audit,
)
from spatial_explorer.agent_runtime.partial_run_readiness import (
    PARTIAL_RUN_READINESS_SCHEMA_VERSION,
    AgentRuntimePartialRunReadinessPreview,
    PartialRunReadinessTask,
    build_partial_run_readiness_preview,
)
from spatial_explorer.agent_runtime.partial_run_command_audit import (
    PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION,
    AgentRuntimePartialRunCommandAudit,
    PartialRunCommandAuditRecord,
    PartialRunCommandIssue,
    PartialRunTaskCommandAudit,
    build_partial_run_command_audit,
)
from spatial_explorer.agent_runtime.scorer_input_audit import (
    SCORER_INPUT_AUDIT_SCHEMA_VERSION,
    AgentRuntimeScorerInputAudit,
    ScorerInputCommandAudit,
    build_scorer_input_audit,
)
from spatial_explorer.agent_runtime.scorer_input_resolution_audit import (
    SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION,
    AgentRuntimeScorerInputResolutionAudit,
    ScorerInputCandidateResource,
    ScorerInputResolutionCommand,
    ScorerInputResolutionLeaderboard,
    build_scorer_input_resolution_audit,
)
from spatial_explorer.agent_runtime.scorer_input_manifest_mapping_preview import (
    SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION,
    AgentRuntimeScorerInputManifestMappingPreview,
    ScorerInputManifestMappingRecord,
    apply_scorer_input_manifest_mapping_preview,
    build_scorer_input_manifest_mapping_preview,
)
from spatial_explorer.agent_runtime.scorer_input_mapping_gate import (
    SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION,
    AgentRuntimeScorerInputMappingGate,
    ScorerInputMappingGateCheck,
    build_scorer_input_mapping_gate,
)
from spatial_explorer.agent_runtime.cci_scope_resolution_audit import (
    CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION,
    AgentRuntimeCciScopeResolutionAudit,
    CciScopeCommandRecord,
    build_cci_scope_resolution_audit,
)

__all__ = [
    "ARTIFACT_DEPENDENCY_AUDIT_SCHEMA_VERSION",
    "CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION",
    "CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION",
    "CCI_SCOPE_RESOLUTION_AUDIT_SCHEMA_VERSION",
    "PARTIAL_RUN_COMMAND_AUDIT_SCHEMA_VERSION",
    "PARTIAL_RUN_READINESS_SCHEMA_VERSION",
    "SCORER_INPUT_AUDIT_SCHEMA_VERSION",
    "SCORER_INPUT_MANIFEST_MAPPING_PREVIEW_SCHEMA_VERSION",
    "SCORER_INPUT_MAPPING_GATE_SCHEMA_VERSION",
    "SCORER_INPUT_RESOLUTION_AUDIT_SCHEMA_VERSION",
    "SDD_TRUTH_EXPORT_SCHEMA_VERSION",
    "AgentRuntimePartialRunCommandAudit",
    "AgentRuntimeArtifactDependencyAudit",
    "AgentRuntimeDryRunPlan",
    "AgentRuntimePartialRunReadinessPreview",
    "AgentRuntimeCciInputPreparationReport",
    "AgentRuntimeCciMultisliceInputContract",
    "AgentRuntimeCciMultisliceRunnerPlan",
    "AgentRuntimeCciScopeResolutionAudit",
    "AgentRuntimeConsistencyAudit",
    "AgentRuntimeExecutionManifest",
    "AgentRuntimeInputGapReport",
    "AgentRuntimeReadinessReport",
    "AgentRuntimeRealRunPreflightGate",
    "AgentRuntimeScoringArbitrationGate",
    "AgentRuntimeScorerPreflightReport",
    "AgentRuntimeScorerInputAudit",
    "AgentRuntimeScorerInputManifestMappingPreview",
    "AgentRuntimeScorerInputMappingGate",
    "AgentRuntimeScorerInputResolutionAudit",
    "AgentRuntimeSelectionReport",
    "AgentRuntimeSddMultisliceInputContract",
    "AgentRuntimeSddMultisliceRunnerPlan",
    "AgentRuntimeSddTruthExportReport",
    "ArbitrationRule",
    "ArtifactDependencyIssue",
    "ArtifactDependencyRecord",
    "ArtifactValidationResult",
    "ArtifactValidatorSpec",
    "CORE8_FUNCTIONS",
    "CORE8_PIPELINE_BLUEPRINT_SCHEMA_VERSION",
    "CORE8_PIPELINE_CONSISTENCY_SCHEMA_VERSION",
    "CORE8_RUNTIME_COVERAGE_SCHEMA_VERSION",
    "CandidateToolPlan",
    "CciCsvProbe",
    "CciMultislicePlannedCommand",
    "CciMultisliceRunnerTaskPlan",
    "CciMultisliceSubjob",
    "CciMultisliceTaskInput",
    "CciScopeCommandRecord",
    "CciSliceInput",
    "ClaimGate",
    "ClaimGateRequirement",
    "ConsistencyIssue",
    "Core8FunctionBlueprint",
    "Core8PipelineConsistencyAudit",
    "Core8PipelineConsistencyIssue",
    "Core8PipelineBlueprint",
    "Core8PipelineFunctionAudit",
    "Core8PipelineResources",
    "Core8RuntimeCoverageAudit",
    "Core8RuntimeCoverageFunction",
    "Core8SelectedTool",
    "ExcludedResource",
    "ExecutionInput",
    "ExecutionInputResolution",
    "FunctionTaskContract",
    "DEFAULT_DATA_FEATURE_RANK_WEIGHT",
    "DEFAULT_STATIC_RANK_WEIGHT",
    "HybridPreviewCandidate",
    "HybridPreviewTask",
    "HybridPolicyGate",
    "HybridPolicySpecIssue",
    "InputGapTask",
    "MetricTarget",
    "MetricScoringSpec",
    "MetricSupportCheck",
    "PRIMARY_RANKING_FUNCTIONS",
    "PartialRunReadinessTask",
    "PartialRunCommandAuditRecord",
    "PartialRunCommandIssue",
    "PartialRunTaskCommandAudit",
    "PlannedCommand",
    "PlannedInput",
    "POSTRUN_EXECUTION_SCHEMA_VERSION",
    "POSTRUN_CLAIM_GATE_SCHEMA_VERSION",
    "POSTRUN_REARBITRATION_SCHEMA_VERSION",
    "PreparedCciH5ad",
    "PreflightBlocker",
    "ResourceCheck",
    "RequiredArtifact",
    "SCORED_CANDIDATE_ARBITRATION_SCHEMA_VERSION",
    "SddMultisliceTaskInput",
    "SddMultislicePlannedCommand",
    "SddMultisliceRunnerTaskPlan",
    "SddMultisliceSubjob",
    "SddSampleGroupInput",
    "SddSliceInput",
    "SddTruthExportSubjob",
    "SddTruthExportTask",
    "ScoringCandidate",
    "ScorerDispatchResult",
    "ScorerInputCommandAudit",
    "ScorerInputCandidateResource",
    "ScorerInputManifestMappingRecord",
    "ScorerInputMappingGateCheck",
    "ScorerInputResolutionCommand",
    "ScorerInputResolutionLeaderboard",
    "SELECTION_CAPABILITY_AUDIT_SCHEMA_VERSION",
    "SELECTION_HANDOFF_GATE_SCHEMA_VERSION",
    "SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION",
    "SELECTION_HYBRID_PREVIEW_SCHEMA_VERSION",
    "SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION",
    "SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION",
    "SELECTION_SHADOW_RANKING_SCHEMA_VERSION",
    "LLM_SELECTION_EVIDENCE_SCHEMA_VERSION",
    "LLM_SELECTION_FEEDBACK_REPORT_SCHEMA_VERSION",
    "LLM_RANKING_OVERLAY_SCHEMA_VERSION",
    "REPRESENTATIVE_TOPN_STATUS_REPORT_SCHEMA_VERSION",
    "SelectionCandidate",
    "SelectionCapabilityAudit",
    "SelectionCapabilityFunctionAudit",
    "SelectionHandoffGate",
    "SelectionHandoffChangedTaskReview",
    "SelectionHandoffIssue",
    "SelectionHandoffReview",
    "SelectionHandoffTask",
    "SelectionHybridPreview",
    "SelectionHybridPolicyContract",
    "SelectionHybridPolicySpec",
    "SelectionShadowRankingReport",
    "ShadowCandidate",
    "ShadowExcludedCandidate",
    "TaskConsistencyAudit",
    "TaskExecutionManifest",
    "TaskPreflightGate",
    "TaskScorerPreflight",
    "TaskReadiness",
    "TaskScoringGate",
    "TaskSelectionReport",
    "TaskShadowRanking",
    "apply_scorer_input_manifest_mapping_preview",
    "apply_llm_ranking_overlay",
    "arbitrate_scored_candidates",
    "build_cci_input_preparation_report",
    "build_cci_multislice_input_contract",
    "build_cci_multislice_runner_plan",
    "build_cci_scope_resolution_audit",
    "build_active9_status_report",
    "build_artifact_dependency_audit",
    "build_core8_pipeline_blueprint",
    "build_core8_pipeline_consistency_audit",
    "build_core8_pipeline_steps",
    "build_core8_runtime_coverage_audit",
    "build_execution_manifest",
    "build_input_gap_report",
    "build_partial_run_readiness_preview",
    "build_partial_run_command_audit",
    "build_postrun_claim_gate",
    "re_arbitrate_postrun_execution",
    "build_readiness_report",
    "build_real_run_preflight_gate",
    "build_representative_topn_status_report",
    "build_runtime_consistency_audit",
    "build_scoring_arbitration_gate",
    "build_scorer_preflight_report",
    "build_scorer_input_audit",
    "build_scorer_input_manifest_mapping_preview",
    "build_scorer_input_mapping_gate",
    "build_scorer_input_resolution_audit",
    "build_scored_candidate_record",
    "build_selection_capability_audit",
    "build_selection_handoff_gate",
    "build_selection_handoff_review",
    "build_selection_hybrid_preview",
    "build_selection_hybrid_policy_contract",
    "build_selection_hybrid_policy_spec",
    "build_llm_selection_evidence",
    "build_llm_selection_prompt",
    "build_llm_selection_record",
    "build_llm_selection_tasks",
    "build_llm_selection_feedback_report",
    "build_selection_shadow_ranking_report",
    "build_selection_report",
    "build_sdd_multislice_input_contract",
    "build_sdd_multislice_runner_plan",
    "build_sdd_truth_export_report",
    "canonical_function",
    "prepare_cci_csv_to_h5ad",
    "registry_category_for_function",
    "run_agent_runtime_executor",
    "runtime_skill_for_function",
    "score_command_outputs",
    "render_active9_status_report_markdown",
    "render_representative_topn_status_report_markdown",
    "resolve_execution_inputs",
    "select_candidate_tools",
    "validate_artifact_file",
    "validate_command_artifacts",
    "validator_spec",
    "write_llm_selection_feedback_report",
]
