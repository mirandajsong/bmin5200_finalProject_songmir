;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; Staging of Aortic Stenosis based on 2020 ACC/AHA Guidelines
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; ECHO STUDY AND CLINICAL FACT TEMPLATES
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(deftemplate echo_study
    (slot study_id (type INTEGER))
    (slot subject_id (type INTEGER))
    (slot hadm_id (type INTEGER))
    (slot test_type (type SYMBOL)
        (allowed-symbols TTE TEE stress unknown)))

(deftemplate measurement
    (slot study_id (type INTEGER))
    (slot name_is (type SYMBOL))
    (slot value_is (type NUMBER)))

(deftemplate clinical_context
    (slot study_id (type INTEGER))
    (slot symptomatic (type SYMBOL)
        (allowed-symbols unknown yes no))
    (slot bicuspid_valve (type SYMBOL)
        (allowed-symbols unknown yes no))
    (slot aortic_sclerosis (type SYMBOL)
        (allowed-symbols unknown yes no))
    (slot prior_avr (type SYMBOL)
        (allowed-symbols unknown yes no)))

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; TEMPLATES FOR AS SEVERITY, LV FUNCTION, FLOW AND STAGE
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

(deftemplate as_severity
    (slot study_id (type INTEGER))
    (slot grade_is (type SYMBOL)
        (allowed-symbols unknown none mild moderate severe))
    (slot gradient_is (type SYMBOL)
        (allowed-symbols unknown high low na)))

(deftemplate lv_function
    (slot study_id (type INTEGER))
    (slot status_is (type SYMBOL)
        (allowed-symbols unknown preserved reduced)))

(deftemplate flow_status
    (slot study_id (type INTEGER))
    (slot status_is (type SYMBOL)
        (allowed-symbols unknown normal low)))

(deftemplate as_stage
    (slot study_id (type INTEGER))
    (slot stage_is (type SYMBOL)
        (allowed-symbols unknown no_AS A B C1 C2 D1 D2 D3 indeterminate prosthetic not_assessable))
    (slot certainty_is (type SYMBOL)
        (allowed-symbols none definite possible)))

(deftemplate stage_flag
    (slot study_id (type INTEGER))
    (slot flag_is (type SYMBOL)))

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; INITIALIZATION RULES
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;; RULE: Initialize native valve study
;; INPUT: Echo study without a prior AVR
;; OUTPUT: Unknown AS severity, LV function, flow and stage facts
(defrule initialize "Rule to create unknown severity, LV function, flow and stage facts for each native valve study"
    (echo_study (study_id ?s))
    (clinical_context (study_id ?s) (prior_avr ~yes))
    =>
    (assert (as_severity (study_id ?s)))
    (assert (lv_function (study_id ?s)))
    (assert (flow_status (study_id ?s)))
    (assert (as_stage (study_id ?s)))
)

;; RULE: Initialize prosthetic valve study
;; INPUT: Echo study with a prior AVR
;; OUTPUT: Unknown AS severity, LV function and flow facts; stage prosthetic
(defrule initialize-prosthetic "Rule to exclude prosthetic aortic valves from native AS staging"
    (echo_study (study_id ?s))
    (clinical_context (study_id ?s) (prior_avr yes))
    =>
    (assert (as_severity (study_id ?s)))
    (assert (lv_function (study_id ?s)))
    (assert (flow_status (study_id ?s)))
    (assert (as_stage (study_id ?s) (stage_is prosthetic) (certainty_is definite)))
)

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; AS SEVERITY RULES
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;; RULE: Severe high-gradient AS
;; INPUT: Vmax >= 4 m/s or mean gradient >= 40 mmHg
;; OUTPUT: AS severity severe, gradient high
(defrule severe-high-gradient-check "Rule to grade AS as severe based on peak velocity or mean gradient"
    (logical
        (or (and (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?vmax))
                 (test (>= ?vmax 4.0)))
            (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?mg))
                 (test (>= ?mg 40.0)))
        )
    )
    ?f1 <-(as_severity (study_id ?s) (grade_is unknown))
    =>
    (modify ?f1 (grade_is severe) (gradient_is high))
)

;; RULE: Severe low-gradient AS
;; INPUT: AVA <= 1.0 cm2 + Vmax or mean gradient measured (either one is enough), with no Vmax >= 4 m/s and no mean gradient >= 40 mmHg
;; OUTPUT: AS severity severe, gradient low
(defrule severe-low-gradient-check "Rule to grade AS as severe based on valve area when velocity and gradient are not severe"
    (logical
        (measurement (study_id ?s) (name_is av_area) (value_is ?ava))
        (test (<= ?ava 1.0))
        (measurement (study_id ?s) (name_is av_peak_velocity|av_mean_gradient))
        (not (and (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?v))
                  (test (>= ?v 4.0))))
        (not (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?g))
                  (test (>= ?g 40.0))))
    )
    ?f1 <-(as_severity (study_id ?s) (grade_is unknown))
    =>
    (modify ?f1 (grade_is severe) (gradient_is low))
)

;; RULE: Moderate AS
;; INPUT: Vmax >= 3 m/s or mean gradient >= 20 mmHg, with no Vmax >= 4 m/s, no mean gradient >= 40 mmHg and no AVA <= 1.0 cm2
;; OUTPUT: AS severity moderate, gradient na
(defrule moderate-check "Rule to grade AS as moderate based on peak velocity or mean gradient"
    (logical
        (or (and (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?vmax))
                 (test (>= ?vmax 3.0)))
            (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?mg))
                 (test (>= ?mg 20.0)))
        )
        (not (and (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?v))
                  (test (>= ?v 4.0))))
        (not (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?g))
                  (test (>= ?g 40.0))))
        (not (and (measurement (study_id ?s) (name_is av_area) (value_is ?a))
                  (test (<= ?a 1.0))))
    )
    ?f1 <-(as_severity (study_id ?s) (grade_is unknown))
    =>
    (modify ?f1 (grade_is moderate) (gradient_is na))
)

;; RULE: Mild AS
;; INPUT: Vmax 2.0-2.9 m/s, with no mean gradient >= 20 mmHg and no AVA <= 1.0 cm2
;; OUTPUT: AS severity mild, gradient na
(defrule mild-check "Rule to grade AS as mild based on peak velocity"
    (logical
        (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?vmax))
        (test (and (>= ?vmax 2.0) (< ?vmax 3.0)))
        (not (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?g))
                  (test (>= ?g 20.0))))
        (not (and (measurement (study_id ?s) (name_is av_area) (value_is ?a))
                  (test (<= ?a 1.0))))
    )
    ?f1 <-(as_severity (study_id ?s) (grade_is unknown))
    =>
    (modify ?f1 (grade_is mild) (gradient_is na))
)

;; RULE: No AS
;; INPUT: Vmax < 2 m/s, with no mean gradient >= 20 mmHg and no AVA <= 1.0 cm2
;; OUTPUT: AS severity none, gradient na
(defrule no-as-check "Rule to grade no AS based on peak velocity"
    (logical
        (measurement (study_id ?s) (name_is av_peak_velocity) (value_is ?vmax))
        (test (< ?vmax 2.0))
        (not (and (measurement (study_id ?s) (name_is av_mean_gradient) (value_is ?g))
                  (test (>= ?g 20.0))))
        (not (and (measurement (study_id ?s) (name_is av_area) (value_is ?a))
                  (test (<= ?a 1.0))))
    )
    ?f1 <-(as_severity (study_id ?s) (grade_is unknown))
    =>
    (modify ?f1 (grade_is none) (gradient_is na))
)

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; LV FUNCTION AND FLOW RULES
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;; RULE: Preserved LV function
;; INPUT: LVEF >= 50%
;; OUTPUT: LV function preserved
(defrule lv-preserved "Rule to define LV systolic function as preserved"
    (logical
        (measurement (study_id ?s) (name_is lvef) (value_is ?lvef))
        (test (>= ?lvef 50.0))
    )
    ?f1 <-(lv_function (study_id ?s) (status_is unknown))
    =>
    (modify ?f1 (status_is preserved))
)

;; RULE: Reduced LV function
;; INPUT: LVEF < 50%
;; OUTPUT: LV function reduced
(defrule lv-reduced "Rule to define LV systolic function as reduced"
    (logical
        (measurement (study_id ?s) (name_is lvef) (value_is ?lvef))
        (test (< ?lvef 50.0))
    )
    ?f1 <-(lv_function (study_id ?s) (status_is unknown))
    =>
    (modify ?f1 (status_is reduced))
)

;; RULE: Low flow
;; INPUT: SVi < 35 mL/m2
;; OUTPUT: Flow low
(defrule flow-low "Rule to define transvalvular flow as low"
    (logical
        (measurement (study_id ?s) (name_is stroke_volume_index) (value_is ?svi))
        (test (< ?svi 35.0))
    )
    ?f1 <-(flow_status (study_id ?s) (status_is unknown))
    =>
    (modify ?f1 (status_is low))
)

;; RULE: Normal flow
;; INPUT: SVi >= 35 mL/m2
;; OUTPUT: Flow normal
(defrule flow-normal "Rule to define transvalvular flow as normal"
    (logical
        (measurement (study_id ?s) (name_is stroke_volume_index) (value_is ?svi))
        (test (>= ?svi 35.0))
    )
    ?f1 <-(flow_status (study_id ?s) (status_is unknown))
    =>
    (modify ?f1 (status_is normal))
)

;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;
;; STAGING RULES
;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;;

;; RULE: Not assessable
;; INPUT: No Vmax, mean gradient or AVA measured
;; OUTPUT: Stage not_assessable
(defrule stage-not-assessable "Rule for studies with no peak velocity, mean gradient or valve area"
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    (not (measurement (study_id ?s) (name_is av_peak_velocity|av_mean_gradient|av_area)))
    =>
    (modify ?f1 (stage_is not_assessable) (certainty_is definite))
)

;; RULE: Stage A (at risk)
;; INPUT: No AS + bicuspid valve or aortic sclerosis
;; OUTPUT: Stage A
(defrule stage-A "Rule to define stage A: no AS with bicuspid valve or aortic sclerosis"
    (logical
        (as_severity (study_id ?s) (grade_is none))
        (or (clinical_context (study_id ?s) (bicuspid_valve yes))
            (clinical_context (study_id ?s) (aortic_sclerosis yes)))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is A) (certainty_is definite))
)

;; RULE: No AS
;; INPUT: No AS + no bicuspid valve or aortic sclerosis
;; OUTPUT: Stage no_AS
(defrule stage-no-AS "Rule to define no AS without risk factors"
    (logical
        (as_severity (study_id ?s) (grade_is none))
    )
    (not (clinical_context (study_id ?s) (bicuspid_valve yes)))
    (not (clinical_context (study_id ?s) (aortic_sclerosis yes)))
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is no_AS) (certainty_is definite))
)

;; RULE: Stage B (progressive)
;; INPUT: Mild or moderate AS
;; OUTPUT: Stage B
(defrule stage-B "Rule to define stage B: mild or moderate AS"
    (logical
        (as_severity (study_id ?s) (grade_is mild|moderate))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is B) (certainty_is definite))
)

;; RULE: Stage C1
;; INPUT: Severe high-gradient AS + no symptoms + LVEF >= 50%
;; OUTPUT: Stage C1 (asymptomatic severe AS)
(defrule stage-C1 "Rule to define stage C1: asymptomatic severe AS with normal LVEF"
    (logical
        (as_severity (study_id ?s) (grade_is severe) (gradient_is high))
        (clinical_context (study_id ?s) (symptomatic no))
        (lv_function (study_id ?s) (status_is preserved))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is C1) (certainty_is definite))
)

;; RULE: Stage C2
;; INPUT: Severe high-gradient AS + no symptoms + LVEF < 50%
;; OUTPUT: Stage C2 (asymptomatic severe AS with LV systolic dysfunction)
(defrule stage-C2 "Rule to define stage C2: asymptomatic severe AS with LVEF < 50%"
    (logical
        (as_severity (study_id ?s) (grade_is severe) (gradient_is high))
        (clinical_context (study_id ?s) (symptomatic no))
        (lv_function (study_id ?s) (status_is reduced))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is C2) (certainty_is definite))
)

;; RULE: Stage D1
;; INPUT: Severe high-gradient AS + symptoms
;; OUTPUT: Stage D1 (symptomatic severe high-gradient AS)
(defrule stage-D1 "Rule to define stage D1: symptomatic severe high-gradient AS"
    (logical
        (as_severity (study_id ?s) (grade_is severe) (gradient_is high))
        (clinical_context (study_id ?s) (symptomatic yes))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is D1) (certainty_is definite))
)

;; RULE: Stage D2
;; INPUT: Severe low-gradient AS + symptoms + LVEF < 50%
;; OUTPUT: Stage D2 (possible; needs dobutamine stress echo to confirm)
(defrule stage-D2 "Rule to define stage D2: symptomatic low-flow/low-gradient AS with reduced LVEF"
    (logical
        (as_severity (study_id ?s) (grade_is severe) (gradient_is low))
        (clinical_context (study_id ?s) (symptomatic yes))
        (lv_function (study_id ?s) (status_is reduced))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is D2) (certainty_is possible))
)

;; RULE: Stage D3
;; INPUT: Severe low-gradient AS + symptoms + LVEF >= 50% + SVi < 35 mL/m2 + AVAi <= 0.6 cm2/m2
;; OUTPUT: Stage D3 (paradoxical low-flow/low-gradient AS)
(defrule stage-D3 "Rule to define stage D3: symptomatic low-gradient AS with normal LVEF"
    (logical
        (as_severity (study_id ?s) (grade_is severe) (gradient_is low))
        (clinical_context (study_id ?s) (symptomatic yes))
        (lv_function (study_id ?s) (status_is preserved))
        (flow_status (study_id ?s) (status_is low))
        (measurement (study_id ?s) (name_is av_area_index) (value_is ?avai))
        (test (<= ?avai 0.6))
    )
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is D3) (certainty_is definite))
)

;; RULE: Indeterminate
;; INPUT: Stage still unknown after the first run + (phase fallback)
;; OUTPUT: Stage indeterminate
(defrule stage-indeterminate "Rule for studies that do not fit any guideline stage once all other rules have run"
    (phase fallback)
    ?f1 <-(as_stage (study_id ?s) (stage_is unknown))
    =>
    (modify ?f1 (stage_is indeterminate))
)

;; RULE: Missing LVEF flag
;; INPUT: Indeterminate stage + LVEF not measured
;; OUTPUT: Flag lvef_missing
(defrule flag-lvef-missing "Rule to record that an indeterminate study had no LVEF"
    (as_stage (study_id ?s) (stage_is indeterminate))
    (lv_function (study_id ?s) (status_is unknown))
    =>
    (assert (stage_flag (study_id ?s) (flag_is lvef_missing)))
)
