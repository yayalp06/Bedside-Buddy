# Bedside Buddy: inspection and expansion review

## Original file inspection

- Exactly **100 rows and 100 distinct patient IDs**, with one row per supplied ID.
- All existing columns: **patient_id** only. Inferred type: string identifier. CSV itself does not store types.
- Missing or whitespace-only IDs: **0**. Duplicate IDs/full rows: **0**. Leading/trailing whitespace: **0**. Invalid UUID-shaped strings: **0**.
- No malformed records or duplicate column names. IDs are structurally valid; membership in Synthea source tables was not verified.
- Important coverage gap: the upload is an ID roster, not a merged clinical master. It contains no demographics, admissions, vitals, conditions, medications, or allergies. These cannot be quality-checked or inferred from IDs. No clinical source columns were invented or merged from a different file.

## What was added

The new master has **100 rows × 42 columns**, using numeric patient_id values 100001–100100 as requested, preserving the original IDs in source_patient_id and retaining row order, and adding **40 columns**. All added columns have the bb_ prefix. The original Desktop upload was not modified.

Coverage includes mood/experience, self-reported pain and symptoms, sleep/activity, meals and nonmedical preferences, requests, Buddy conversations, consent-aware family contact, staff actions, alerts/escalation, and five descriptive engineered features. No existing concept was duplicated because the only original column is the identifier. Complementary engineered quantities are explicitly identified in the dictionary.

Each row represents a fictional **24-hour observation window**. The representative request is the highest-priority request within that window, with the latest chosen if tied. Status and experience are recorded at the end-of-window snapshot. Counts cover that same window. Sleep, meals, and light activity can precede the representative symptom episode; activity is not a recommendation following symptoms. All rows intentionally have at least one request and a Buddy interaction. This is a request-bearing sample, not an estimate of how often all hospitalized patients request help. No event-level history is recoverable from these aggregates.

The new patient_id is a sequential project identifier, not a hospital-issued medical record number. source_patient_id is the unchanged identifier from the upload and must be used for future Synthea joins. The numeric IDs are assigned in original row order and are not model features.

Every added Buddy value is synthetic, including free text, priorities, staff acknowledgments, and alerts. No real messages were sent and no real staff actions occurred. bb_data_origin identifies the generation version. Clinical provenance of the original IDs is based on the project context, not established by this file alone.

## Consistency rules and scenario coverage

- Routine (58): comfort, environment, meal choice, family contact, schedule, or company scenarios. Alert level none; no additional escalation.
- Prompt (32): pain, nausea, movement assistance, or dizziness scenarios. Review alert routed to the assigned nurse.
- Urgent (10): new breathing difficulty or chest discomfort scenarios. Urgent alert routed to assigned nurse and charge nurse. All are acknowledged and in progress, with evaluation pending; no recovery or treatment is asserted.
- Response times are fictional scenario values (routine 5–45, prompt 4–15, urgent 1–3 minutes), **not validated clinical service standards**. This mapping demonstrates a capstone routing workflow, not a diagnostic or clinical triage protocol.
- Family opt-out forces message, call, and call-duration counts to zero. A family-contact request always has opt-in. A requested call need not be completed by the snapshot.
- Higher simulated pain tends to reduce sleep; nausea scenarios have lower meal intake. Relationships were deliberately designed, not discovered in clinical observations.
- Resolved requests have no pending staff follow-up. Routine alerts are not_applicable. Resolved prompt alerts are closed; all other alerts are acknowledged.
- Each engineered feature uses the exact documented formula. No abnormal-vitals feature is added because vitals are absent. No additional priority_class duplicates the request-priority label.

Scenario family allocation: blanket 10, noise 10, food 8, family 10, schedule 10, company 10, pain 10, nausea 8, mobility 8, dizzy 6, breathing 5, chest 5. Allocation was chosen to exercise all categories, not calibrated to real prevalence. Generation used a deterministic seeded pseudorandom process (seed 20261001; generator version v1), with assignment shuffled independently of patient IDs. All original source patient IDs are treated as opaque strings; no demographic traits were inferred.

## Missingness and validation

The output intentionally has no blank cells. The literal none_reported means no symptom reported in that field, not proof of absence of illness. not_applicable denotes a non-existent routing alert. Zero means a simulated measured count/amount of zero, not missing data. The dictionary lists types, units, categories, meanings, formulas, and ML roles for every added field. Synthetic ranges are generation limits, not normal clinical ranges.

Checks cover 100 unique IDs, unchanged source values/order, source-file SHA-256, all-field completeness, numeric bounds, consent/count consistency, urgent routing, staff/status relationships, and engineered calculations. The separate source hash is 77ddb47683e66003073b9ac9607fdaf30de2501c8e5d7025db9b058f75a0d7c2.

## Before preprocessing or ML

The capstone can explore this Buddy layer, but the clinical portion remains absent. Merge the actual Synthea tables using source_patient_id before attempting age, vital-sign, medication, or clinical analyses. Do not describe this roster as a completed clinical merge.

Use bb_request_priority as a **synthetic demonstration target** if pursuing request classification. Start with bb_request_text as the input. Exclude patient_id, source_patient_id, and provenance columns from model predictors. Treat bb_scenario_group as a split/grouping aid only. Exclude alert, escalation, staff, response, request-status, experience, and conversation-summary fields: they are downstream of or generated from the label. Request type is also an annotation and can reveal the template mapping. Symptom/pain fields are scenario-conditioned, so performance using them is partly built into the generator.

Avoid random row splitting as the sole evaluation: templates and near-identical wording recur across patients. Group by scenario/template or deduplicate request wording before splitting; keep all preprocessing fitted only on training data. Family-group holdout can also withhold an entire request meaning, so report that limitation and class coverage. For credible evaluation, add independently authored, separately labeled test requests. With only 100 designed synthetic cases, model results demonstrate pipeline behavior, not clinical accuracy or real-world generalization. Descriptive feature pairs such as meal consumed/uneaten are mathematically redundant; choose one where appropriate. No model, imputation, train/test split, or clinical validation was performed in this step.
