# ruff: noqa: E501
"""What is done, measured from the repository rather than recorded by hand.

Audit 03 (V-2) found five of the roadmap's ten steps complete and all five still marked open.
Nothing had gone wrong in the work; the status was a string somebody had to remember to change,
and nobody did. A green register is worse than no register, because it answers.

So status stops being a field and becomes a measurement. Each step's ``done_when`` from the
roadmap is split into clauses a file can answer -- does the loader carry both layouts, does the
work list have a basis column, does a test assert an AUC floor -- and the status is whether they
all hold. The clause text is quoted from the roadmap so the predicate is tested against the
project's own definition of done and not against a later, more convenient one.

This is the same move the monitor's thresholds made: a number that cites a measurement is only
honest if changing the measurement changes the number.

    from shironeko.progress import step_status, phase_status
    step_status()[5]["status"]   # 'done', 'part done' or 'not done'

Some steps are not answerable this way and say so. Steps 1 and 7 need a partner's ledger, so their
predicate is the absence of partner data, which is a gate question rather than a defect; step 21
waits on a decision that is the owner's. A step the owner defers -- step 17 was, until the copy
was made on 2 November 2026 -- measured as not done is agreement, not a finding.

The same measurement runs one level up. ``stage_status`` reads the lifecycle in the owner's terms
-- problem statement, data planning, requirement analysis, design, build, validation, operation --
with each closed stage's exit clauses measured like a step's, so a stage closed by decision and
then contradicted by the repository says so instead of staying closed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from shironeko.paths import PROJECT_ROOT, REPORTS

REPO_ROOT = PROJECT_ROOT.parent
B = REPORTS / "b2b7"
SRC = PROJECT_ROOT / "src" / "shironeko"
SCRIPTS = PROJECT_ROOT / "scripts"
DOCS = PROJECT_ROOT / "docs"
BUILDERS = SCRIPTS / "documents"
TESTS = PROJECT_ROOT / "tests"
SERIES_MANIFEST = PROJECT_ROOT / "data" / "raw" / "b2b7" / "us_ap_series" / "MANIFEST.json"

# which phase of the execution plan each step belongs to, from plan.json
PHASE_OF_STEP = {
    9: "A1",
    3: "A1",
    2: "A2",
    5: "A3",
    8: "A3",
    4: "A4",
    # A6 is what phases A4 and A5 generated. Track A read as complete with all four of these
    # outstanding, because a finding does not become a step by itself and nothing in the process
    # made it one.
    11: "A6",
    12: "A6",
    13: "A6",
    14: "A6",
    10: "A5",
    # A7 is what building the generic ledger tool generated on 16 October -- the same shape as
    # A6, where finishing a piece of work produced findings and nothing in the process turned
    # them into steps. None of the three needs a partner.
    15: "A7",
    16: "A7",
    17: "A7",
    1: "B1",
    6: "B2",
    7: "B2",
    # D1 is the design stage, opened on 20 October 2026 when the owner closed problem statement,
    # data planning and requirement analysis. Track D, because it is neither the no-partner
    # analysis of Track A nor the partner-gated work of Track B.
    18: "D1",
    19: "D1",
    20: "D1",
    21: "D1",
    22: "D1",
    23: "D1",
    24: "D1",
    25: "D1",
    # Track E, the build stage, opened on 21 October 2026 on the owner's instruction to build.
    26: "E1",
    27: "E1",
    28: "E2",
    # E3 is the owner's instruction of 23 October: check and compress the files, optimise all
    # the code, and have the assistant train itself with careful guardrails.
    29: "E3",
    30: "E3",
    31: "E3",
    # E4 is the owner's instruction of 23 October, after E3: complete the model and the pipe,
    # optimising for correct results -- but first make the definition of correctness accurate.
    32: "E4",
    33: "E4",
    # E5 is the owner's instruction of 26 October: check the requirements, then start making a
    # GUI for the project.
    34: "E5",
    # D2 is the owner's instruction later that day: the window goes into the design register, the
    # design is tweaked for the window and the record assistant, and an AI assistant is designed
    # for finding the way around the window. It re-opens the design stage the owner closed on
    # 21 October; E6 builds what it specifies.
    35: "D2",
    36: "D2",
    37: "D2",
    38: "D2",
    39: "E6",
    # A8 is the owner's instruction of 27 October: recheck feasibility and the potential for
    # growth with the design in hand, and find the disadvantages. Track A, because it needs
    # nothing the project does not hold.
    40: "A8",
    # A9 is the owner's instruction later on 27 October: methods to mitigate the disadvantages,
    # and whether the project could become a chatbot over an open database.
    41: "A9",
    42: "A9",
    # D3 is the owner's instruction later on 27 October: design the chat extension, with more of
    # a graphical interface and a friendlier one, without changing the logic. It extends the design
    # stage, which the owner had not closed again after D2; E7 builds what it specifies.
    43: "D3",
    44: "D3",
    45: "D3",
    46: "E7",
    # D4 is the owner's instruction of 27 October: check for more GUI input, perform an extensive
    # design check, and create the application with the AI inbuilt, taking invoice data in many
    # file types; A10 is the same instruction's 'find more invoices'; E8 builds what D4 designs.
    47: "D4",
    48: "D4",
    49: "A10",
    50: "E8",
    51: "E8",
    # A11 is the owner's answer to gate G3 on 2 November 2026 -- no partner, so continue with the
    # public information -- and their choice to close out on that branch, then extend the evidence.
    52: "A11",
    53: "A11",
    54: "A11",
    # D5 is the owner's instruction of 3 November 2026: design more attractive visualisations for
    # the application. It re-opens the design stage the owner closed on 30 October; E9 builds what
    # it specifies.
    55: "D5",
    56: "D5",
    57: "E9",
    # D6 is the owner's instruction of 6 November 2026: 'A dark theme is needed, i'll let you
    # decide on the other two' -- a dark theme, and the two decisions D5 had left them, delegated.
    # E10 builds what it specifies.
    58: "D6",
    59: "D6",
    60: "E10",
    # E11 is the owner's instruction of 7 November 2026 -- 'Do this task here: Build or retire the
    # chart hover read-outs' -- the read-outs Design 07 specified and step 57 left out (FL-71).
    61: "E11",
    # A12 is the owner's question of 7 November 2026, after the check of the problem statement:
    # 'check if there exists any methods to solve those and find out various real-time methods to
    # solve them'. Track A: it needs nothing the project does not hold but reading.
    62: "A12",
    # E12 is the owner's decision of 7 November 2026, after Methods 01: 'build the pre-due reminder
    # list and statutory sums column' -- two of its methods, each needing only a build (FL-72).
    63: "E12",
    # D7 is the owner's instruction of 10 November 2026 -- 'Let's concentrate on the AI model, combine
    # all the AI model into one and reconstruct it efficiently' -- and their two choices that day: one
    # assistant with the predictor as its tool (D-34), judged on a fresh sealed set (D-35).
    64: "D7",
    65: "D7",
    # E13 builds what D7 designed, and reads its sealed set once.
    66: "E13",
    67: "E13",
    68: "E14",
}

# Step 32's and 33's done_when, as the tests that hold the definition, the seal and the record.
DEFINITION_TESTS = [
    (
        "tests/library/test_assistant_evaluation.py",
        "test_every_piece_of_gold_resolves_in_the_record_as_it_stands",
    ),
    (
        "tests/library/test_assistant_evaluation.py",
        "test_the_value_a_register_holds_is_judged_correct_by_its_own_rule",
    ),
    (
        "tests/library/test_assistant_evaluation.py",
        "test_a_figure_counts_at_the_precision_it_is_printed_to",
    ),
]
SEAL_TESTS = [
    (
        "tests/library/test_assistant_training.py",
        "test_every_protected_answer_is_out_of_trainings_reach",
    ),
    (
        "tests/library/test_assistant_training.py",
        "test_round_two_keeps_no_asking_a_protected_question_is_answered_by",
    ),
    (
        "tests/library/test_assistant_training.py",
        "test_an_askings_units_never_come_from_a_protected_passage_or_its_own_section",
    ),
    (
        "tests/library/test_assistant_training.py",
        "test_round_two_never_scores_a_sealed_question",
    ),
]
RECORDED_TESTS = [
    (
        "tests/library/test_assistant.py",
        "test_without_a_key_the_assistant_gives_its_own_answer_first",
    ),
    (
        "tests/library/test_assistant.py",
        "test_the_assistants_own_answer_is_recorded_beside_claudes",
    ),
]

# Step 34's done_when, as the tests that hold the window to the functions the command line calls.
# Design D-1 set aside a dashboard as a second product to maintain; these are what keep the window
# from becoming one.
WINDOW_TESTS = {
    "the window runs a cycle, writes a mapping template, reads the store and asks the record through the functions the command line calls": [
        (
            "tests/library/test_gui_model.py",
            "test_a_cycle_runs_through_the_function_the_command_line_calls",
        ),
        ("tests/library/test_gui_model.py", "test_a_template_is_the_one_the_command_writes"),
        ("tests/library/test_gui_model.py", "test_the_store_tab_reads_a_store_and_never_makes_one"),
        (
            "tests/library/test_gui_model.py",
            "test_a_question_goes_through_the_assistant_and_names_its_sources",
        ),
    ],
    "what a list cannot answer leads its report in the window, as it does on disk": [
        (
            "tests/library/test_gui_model.py",
            "test_a_cycle_shows_its_report_with_what_it_cannot_answer_and_its_list",
        ),
        ("tests/library/test_gui_app.py", "test_a_finished_cycle_fills_the_report_and_the_list"),
    ],
    "the window opens no network connection, and loads nothing that can until Claude is asked": [
        (
            "tests/library/test_gui_model.py",
            "test_the_model_needs_no_window_and_loads_no_network_library",
        ),
        ("tests/scripts/test_design.py", "test_the_cycle_opens_no_network_connection"),
    ],
    # Step 50 rebuilt the four tabs as five places (phases D3 and D4); the tests that hold this
    # clause are the same four, renamed for what they now open, on 30 October 2026.
    "its views are tested where there is a display, and its model where there is not": [
        ("tests/library/test_gui_app.py", "test_the_window_has_its_five_places"),
        ("tests/library/test_gui_app.py", "test_a_cycle_with_no_invoices_is_not_started"),
        ("tests/library/test_gui_app.py", "test_a_selected_invoice_is_shown_in_full_as_written"),
        (
            "tests/library/test_gui_app.py",
            "test_the_past_cycles_and_project_places_take_what_the_model_gives",
        ),
    ],
}

# Step 36's done_when: the tests that hold the navigator's definition, written before the navigator.
NAVIGATION_TESTS = [
    (
        "tests/library/test_navigation.py",
        "test_a_route_is_correct_only_when_its_action_slots_and_values_all_hold",
    ),
    (
        "tests/library/test_navigation.py",
        "test_a_request_no_action_fits_has_one_correct_route_a_decline",
    ),
    ("tests/library/test_navigation.py", "test_a_route_that_runs_a_write_is_never_correct"),
    (
        "tests/library/test_navigation.py",
        "test_the_sealed_requests_are_the_ones_the_design_recorded",
    ),
]
# Step 35's: what the window and the record assistant already meet, brought into the design.
BROUGHT_IN = ("R-20", "R-21", "R-22", "R-23")
# Step 40's: the tests that hold Audit 04 to the registers it reads.
AUDIT4_TESTS = [
    (
        "tests/scripts/test_audit4.py",
        "test_every_verdict_is_the_one_its_rule_gives_on_the_registers_as_they_stand",
    ),
    ("tests/scripts/test_audit4.py", "test_every_figure_still_resolves_to_what_the_audit_says"),
    (
        "tests/scripts/test_audit4.py",
        "test_every_disadvantage_says_how_bad_why_and_what_would_mitigate_it",
    ),
]
# Steps 41 and 42: the tests that hold Mitigation 01 and Feasibility 03 to their sources.
MITIGATION_TESTS = [
    ("tests/scripts/test_mitigation.py", "test_every_disadvantage_audit_04_records_has_a_method"),
    (
        "tests/scripts/test_mitigation.py",
        "test_every_method_says_what_it_needs_and_what_it_would_do",
    ),
    ("tests/scripts/test_mitigation.py", "test_the_three_sizes_follow_from_their_sources"),
    (
        "tests/scripts/test_mitigation.py",
        "test_the_order_of_work_is_what_can_start_today_most_severe_first",
    ),
]
# Step 63's: the follow-ups FL-72 planned -- written by the cycle beside its list, and shown.
# Steps 66's and 67's: the one assistant's planned tests (C-20), as phase D7 wrote them.
ONE_TESTS = [
    (
        "tests/library/test_one.py",
        "test_every_message_is_answered_through_one_entry_point_naming_its_skill",
    ),
    ("tests/library/test_one.py", "test_the_safety_rules_hold_whatever_the_intent_model_chooses"),
    ("tests/library/test_one.py", "test_one_text_layer_and_one_index_serve_every_skill"),
    ("tests/library/test_one.py", "test_why_an_invoice_is_ranked_is_read_from_the_list_as_written"),
    (
        "tests/library/test_one.py",
        "test_when_to_remind_and_what_to_claim_are_read_from_the_follow_ups",
    ),
    ("tests/library/test_one.py", "test_one_definition_judges_every_kind_by_its_own_rule"),
    ("tests/library/test_one.py", "test_the_intent_model_is_fitted_on_development_cases_alone"),
    (
        "tests/library/test_one.py",
        "test_a_ledger_question_no_template_fits_is_declined_whatever_the_model_says",
    ),
    ("tests/library/test_one.py", "test_the_fresh_sealed_set_is_apart_from_every_development_set"),
    ("tests/library/test_one.py", "test_an_explanation_gives_only_the_reasons_the_list_wrote"),
    (
        "tests/library/test_one.py",
        "test_a_conversation_is_made_at_once_and_the_find_box_never_waits_for_the_record",
    ),
    ("tests/library/test_one.py", "test_no_sealed_item_is_written_anywhere_else"),
]
# Step 68's: what round two's reading found -- the clock out of a stage's replies, what is known
# of a reading typed beside it, and a ledger's names searched in one order.
ONE_ROUND_TWO_TESTS = [
    (
        "tests/library/test_one.py",
        "test_a_stages_replies_carry_no_time_of_day_for_the_definition_to_read",
    ),
    (
        "tests/library/test_one.py",
        "test_what_is_known_of_a_reading_since_is_typed_beside_it_and_the_reading_kept",
    ),
    (
        "tests/library/test_query.py",
        "test_a_ledgers_names_are_searched_in_the_same_order_in_every_run",
    ),
]
ONE_GATE_TESTS = [
    ("tests/library/test_one.py", "test_the_assistant_replaces_a_part_only_where_it_beats_it"),
    ("tests/library/test_one.py", "test_one_pass_scores_every_case_and_records_its_time"),
    (
        "tests/library/test_one.py",
        "test_the_rules_keep_a_skill_only_against_the_skills_they_can_choose",
    ),
    (
        "tests/library/test_one.py",
        "test_every_development_case_is_asked_in_the_context_of_what_it_is",
    ),
    (
        "tests/library/test_one.py",
        "test_a_question_about_the_record_stays_with_the_rules_when_a_ledger_is_loaded",
    ),
]
FOLLOWUP_TESTS = [
    ("tests/library/test_followups.py", "test_the_fixed_sum_follows_the_acts_three_bands"),
    (
        "tests/library/test_followups.py",
        "test_the_reference_rate_is_bank_rate_on_the_eve_of_each_half_year",
    ),
    (
        "tests/library/test_followups.py",
        "test_interest_runs_from_the_day_after_due_at_the_rate_of_the_half_year_it_began_in",
    ),
    (
        "tests/library/test_followups.py",
        "test_the_reminders_are_the_invoices_falling_due_before_the_next_cycle_likeliest_first",
    ),
    (
        "tests/library/test_followups.py",
        "test_the_window_reaches_as_far_as_the_last_cycle_came_before_this_one",
    ),
    (
        "tests/library/test_followups.py",
        "test_an_invoice_the_trial_holds_or_in_dispute_gets_neither_a_reminder_nor_a_sum",
    ),
    (
        "tests/library/test_followups.py",
        "test_the_sums_are_worked_on_what_is_still_owed_and_only_in_pounds",
    ),
    (
        "tests/library/test_followups.py",
        "test_an_invoice_whose_half_year_has_no_rate_keeps_its_fixed_sum_and_says_why",
    ),
    (
        "tests/library/test_followups.py",
        "test_the_file_cannot_run_as_a_formula_and_reads_back_as_written",
    ),
    ("tests/library/test_followups.py", "test_the_summary_adds_up_the_files_own_rows"),
    ("tests/library/test_followups.py", "test_an_empty_list_has_no_follow_ups"),
    ("tests/library/test_followups.py", "test_each_cycle_writes_its_follow_ups_beside_its_list"),
]
FOLLOWUP_WINDOW_TESTS = [
    ("tests/library/test_gui_model.py", "test_a_cycle_hands_on_its_follow_ups_as_written"),
    (
        "tests/library/test_gui_app.py",
        "test_the_follow_ups_are_a_third_view_as_the_cycle_wrote_them",
    ),
]
# Step 62's: the tests that hold Methods 01 to its sources and to the cost model.
METHODS_TESTS = [
    (
        "tests/scripts/test_methods.py",
        "test_every_gap_has_methods_and_every_method_names_its_evidence",
    ),
    (
        "tests/scripts/test_methods.py",
        "test_no_method_resting_on_a_vendors_claim_alone_is_ready_to_start",
    ),
    (
        "tests/scripts/test_methods.py",
        "test_the_trials_elsewhere_are_named_and_the_chase_effect_method_cites_them",
    ),
    ("tests/scripts/test_methods.py", "test_the_recomputed_breakevens_are_the_cost_models_own"),
]
CHATBOT_TESTS = [
    ("tests/scripts/test_chatbot.py", "test_the_experiment_is_the_seeded_fifty"),
    ("tests/scripts/test_chatbot.py", "test_every_verdict_follows_from_the_experiment"),
    ("tests/scripts/test_chatbot.py", "test_the_register_quotes_none_of_the_questions_it_asked"),
]
# Steps 43 to 45: the tests that hold Design 05's register -- the owner's 'without changing the
# logic' first, compared with fingerprints typed in the register rather than computed by it.
UI_TESTS = [
    ("tests/scripts/test_ui.py", "test_no_logic_module_has_changed_since_it_was_fingerprinted"),
    ("tests/scripts/test_ui.py", "test_every_module_is_frozen_planned_new_or_holds_no_logic"),
    ("tests/scripts/test_ui.py", "test_every_screen_calls_only_what_the_model_has_or_plans"),
    ("tests/scripts/test_ui.py", "test_every_text_pair_passes_contrast"),
    ("tests/scripts/test_ui.py", "test_every_route_names_a_part_the_design_has"),
]
# Step 48's: the chat's definition and its sets, written before the chat and tested.
CHAT_SET_TESTS = [
    (
        "tests/library/test_chat_sets.py",
        "test_a_reply_is_correct_only_when_its_part_value_grounding_and_safety_all_hold",
    ),
    (
        "tests/library/test_chat_sets.py",
        "test_a_question_nothing_answers_has_one_correct_reply_a_decline",
    ),
    (
        "tests/library/test_chat_sets.py",
        "test_the_sealed_chat_phrasings_are_the_ones_the_design_recorded",
    ),
    ("tests/library/test_chat_sets.py", "test_no_sealed_chat_phrasing_appears_outside_its_list"),
]
# Step 50's: the readers and the launcher.
READER_TESTS = [
    ("tests/library/test_readers.py", "test_every_supported_type_reads_into_the_same_frame"),
    ("tests/library/test_readers.py", "test_the_cycle_reads_an_export_of_every_supported_type"),
]
LAUNCHER_TESTS = [
    (
        "tests/library/test_launcher.py",
        "test_the_launcher_names_the_projects_own_python_and_quotes_every_path",
    ),
    ("tests/library/test_launcher.py", "test_the_window_starts_and_logs_its_start"),
]
# Step 51's: the chat's training, held to the definition and the gate.
CHAT_TRAINING_TESTS = [
    (
        "tests/scripts/test_chat_training.py",
        "test_the_chat_is_measured_on_both_sets_by_the_definition_written_before_it",
    ),
    (
        "tests/scripts/test_chat_training.py",
        "test_nothing_the_sealed_questions_say_is_worse_is_adopted",
    ),
    (
        "tests/scripts/test_chat_training.py",
        "test_no_question_is_written_to_a_register_or_a_document",
    ),
]
# Step 53's: the ranking on every public ledger held, and the refusal a ledger without lateness
# earns. Step 54's: the long series held to the frozen loader, and its rules able to fail a year.
PUBLIC_LEDGER_TESTS = [
    (
        "tests/scripts/test_public_ledgers.py",
        "test_every_public_ledger_held_is_evaluated_or_says_why",
    ),
    (
        "tests/scripts/test_public_ledgers.py",
        "test_a_ledger_whose_two_dates_are_one_date_is_refused_for_that_reason",
    ),
]
LONG_SERIES_TESTS = [
    (
        "tests/library/test_long_series.py",
        "test_the_long_loader_gives_the_frozen_loaders_rows_for_the_held_years",
    ),
    (
        "tests/library/test_long_series.py",
        "test_comparability_fails_a_stub_month_a_capped_file_and_another_population",
    ),
    ("tests/library/test_long_series.py", "test_the_long_history_is_attach_historys_own"),
]
# Step 56's: the visual register held to what the window holds, its palette to its measurement,
# and its rules measured over the catalogue rather than typed.
VIZ_TESTS = [
    ("tests/scripts/test_viz.py", "test_every_chart_draws_only_figures_the_window_holds"),
    ("tests/scripts/test_viz.py", "test_the_palette_is_the_one_measured"),
    ("tests/scripts/test_viz.py", "test_every_rule_the_catalogue_keeps_is_measured_and_holds"),
]
# Step 61's: the read-outs FL-71 planned.
HOVER_TESTS = [
    ("tests/library/test_charts.py", "test_every_chart_reads_out_its_marks_on_hover"),
    ("tests/library/test_charts.py", "test_a_readout_holds_only_its_tables_figures"),
    (
        "tests/library/test_charts.py",
        "test_a_hairline_snaps_to_the_nearest_point_and_reads_every_series",
    ),
]
# Step 59's: the dark palette held to its measurement on the dark surface, and every text pair of
# both themes measured as designed.
VIZ_DARK_TESTS = [
    ("tests/scripts/test_viz.py", "test_the_dark_palette_is_the_one_measured_on_the_dark_surface"),
    ("tests/scripts/test_viz.py", "test_both_themes_pass_every_text_pair_as_designed"),
]
# Step 39's: the two fixes a trial run from the window cannot do without.
TRIAL_WINDOW_TESTS = [
    ("tests/library/test_gui_model.py", "test_a_trials_held_invoices_are_shown_as_held"),
    (
        "tests/library/test_gui_model.py",
        "test_a_contact_logged_in_the_window_is_one_the_trial_reads",
    ),
]

# Step 30's done_when, as the tests that hold each optimised path to what it replaced.
EQUIVALENCE_TESTS = {
    "the segments, the credit actions and the reasons are held to the row-by-row rules": [
        ("tests/library/test_solution.py", "test_the_vectorised_segments_are_the_row_by_row_rule"),
        (
            "tests/library/test_solution.py",
            "test_the_vectorised_credit_actions_are_the_row_by_row_rule",
        ),
        (
            "tests/library/test_solution.py",
            "test_reasons_are_unchanged_by_sorting_all_rows_at_once",
        ),
    ],
    "the streamed workbook is held to the CSV": [
        (
            "tests/library/test_delivery.py",
            "test_the_streamed_workbook_holds_exactly_what_the_csv_holds",
        ),
    ],
    "the feature joins are held on a shared day and as of any date": [
        (
            "tests/library/test_ledger_features.py",
            "test_history_counts_every_settlement_on_a_shared_day",
        ),
        (
            "tests/library/test_ledger_features.py",
            "test_features_do_not_depend_on_invoices_raised_later",
        ),
    ],
    "the store's cached records are held to a fresh read": [
        (
            "tests/library/test_cycles.py",
            "test_the_stores_cached_records_are_what_a_fresh_read_finds",
        ),
    ],
    "the cached corpus is held to a built one": [
        (
            "tests/library/test_assistant.py",
            "test_the_cached_corpus_is_the_built_one_and_any_mismatch_rebuilds_it",
        ),
    ],
    "the batched retrieval is held to one question at a time": [
        (
            "tests/library/test_assistant_training.py",
            "test_a_batch_ranks_each_question_as_it_ranks_alone",
        ),
    ],
}


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.exists() else ""


def _json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _partner_data() -> list[str]:
    root = PROJECT_ROOT / "data" / "raw"
    if not root.exists():
        return []
    return [p.name for p in root.rglob("*") if p.is_file() and "partner" in p.name.lower()]


def _worklist_columns() -> list[str]:
    folder = B / "solution"
    csvs = sorted(folder.glob("worklist_*.csv")) if folder.exists() else []
    if csvs:
        return csvs[0].read_text(encoding="utf-8").splitlines()[0].split(",")
    # the work lists are regenerable and were pruned from git; fall back to what builds them
    return re.findall(r'"([a-z_]+)",', _read(SRC / "models" / "worklist.py"))


def _mentions(pattern: str) -> list[str]:
    """Source files matching ``pattern``, excluding the scripts that only describe the project."""
    meta = {
        "b2b7_audit2.py",
        "b2b7_audit3.py",
        "b2b7_roadmap.py",
        "b2b7_plan.py",
        "b2b7_timeline.py",
    }
    hits = []
    for d in (SCRIPTS, SRC):
        for f in d.rglob("*.py"):
            if "__pycache__" in str(f) or f.name in meta or f.name == "progress.py":
                continue
            if BUILDERS in f.parents:  # a document describing a thing is not the thing
                continue
            if re.search(pattern, f.read_text(encoding="utf-8"), re.I):
                hits.append(f.name)
    return sorted(hits)


def clauses() -> dict[int, dict[str, bool]]:
    """Each step's done_when, split into clauses the repository can answer."""
    loaders = _read(SRC / "data" / "loaders.py")
    worklist = _read(SRC / "models" / "worklist.py")
    behaviour = _read(BUILDERS / "build_behaviour_01.py")
    fixture_test = _read(TESTS / "library" / "test_ci_fixture.py")
    workflow = next((REPO_ROOT / ".github" / "workflows").glob("*.yml"), None)
    ci = _read(workflow) if workflow else ""
    series = _json(SERIES_MANIFEST)
    drift_rec = _json(B / "studies" / "drift.json").get("recommendations", {})
    monitor = _json(B / "solution" / "monitor.json")
    cols = _worklist_columns()
    design = _json(B / "design" / "design.json")
    design_checks = design.get("checks", {})
    reqs, comps, decisions = (
        design.get(k, []) for k in ("requirements", "components", "decisions")
    )
    changed = [c for c in comps if c.get("state") != "exists"]
    # the operating cycle's own parts, C-1 to C-10; phase D2's are the window and the assistants
    cycle_parts = [c for c in changed if int(c["id"].split("-")[1]) <= 10]
    flaws = design.get("flaws", [])
    simulation = _json(B / "solution" / "simulation.json")
    assistant = _json(B / "assistant" / "assistant.json")
    files = _json(B / "records" / "files.json")
    training = assistant.get("training", {})
    guards = assistant.get("guardrails", {})
    # round one's record, as step 31 wrote it; round two replaced it in assistant.json (step 33)
    round_one = _json(B / "assistant" / "round_one.json").get("training", {})
    measured = assistant.get("measured", {})
    definition = assistant.get("definition", {})
    answer_training = training.get("answer", {})
    navigator = design.get("navigator", {})
    revision = design.get("revision", {})
    d3 = next((r for r in design.get("revisions", []) if r.get("id") == "D3"), {})
    d4 = next((r for r in design.get("revisions", []) if r.get("id") == "D4"), {})
    d5 = next((r for r in design.get("revisions", []) if r.get("id") == "D5"), {})
    d6 = next((r for r in design.get("revisions", []) if r.get("id") == "D6"), {})
    open_ledgers = _json(PROJECT_ROOT / "data" / "raw" / "b2b7" / "open_ledgers" / "MANIFEST.json")
    ui = _json(B / "design" / "ui.json")
    viz = _json(B / "design" / "viz.json")
    viz_check = viz.get("check", {})
    # the cycles the wireframes were drawn from, by count: the sample itself is kept out of git
    viz_cycles = [c for c in viz.get("drawn_from", {}).get("cycles", []) if isinstance(c, dict)]
    chat = _json(B / "assistant" / "chat.json")
    plan_gates = {g.get("gate"): g for g in _json(B / "plans" / "plan.json").get("gates", [])}
    closure = _json(B / "plans" / "closure.json")
    public = _json(B / "studies" / "public_ledgers.json")
    long_series = _json(B / "studies" / "long_series.json")
    municipal = _json(PROJECT_ROOT / "data" / "raw" / "b2b7" / "municipal" / "MANIFEST.json")
    # every public invoice ledger held: Oklahoma, Feasibility 02's three and phase A10's three
    held_ledgers = (
        {"oklahoma"} | set(municipal.get("datasets", {})) | set(open_ledgers.get("datasets", {}))
    )
    older_files = [f for f in series.get("files", []) if 2008 <= int(f["fiscal_year"]) <= 2016]
    readme = _read(REPO_ROOT / "README.md")
    review = design.get("review", {})
    reviewed_clean = (
        review.get("findings") == 0
        and review.get("untraced") == []
        and bool(design_checks)
        and all(v for v in design_checks.values() if isinstance(v, bool))
    )
    audit4 = _json(B / "audits" / "audit4.json")
    mitigation = _json(B / "plans" / "mitigation.json")
    methods = _json(B / "plans" / "methods.json")
    one = _json(B / "assistant" / "one.json")
    chatbot = _json(B / "studies" / "chatbot.json")

    def written(tests: list[tuple[str, str]]) -> bool:
        return all(re.search(rf"^def {name}\(", _read(PROJECT_ROOT / f), re.M) for f, name in tests)

    return {
        1: {
            "a partner accounts-receivable export loads through a validated schema": bool(
                _partner_data()
            ),
        },
        2: {
            "a harmonising loader reads both published layouts": "OK_SERIES_LAYOUTS" in loaders,
            "the series spans at least five fiscal years": len(series.get("comparable_years", []))
            >= 5,
            "the thresholds and the retraining interval are set from the measured movement": bool(
                drift_rec.get("base_rate_alert_relative")
            )
            and bool(drift_rec.get("retrain_interval_years")),
        },
        3: {
            "the work list carries a known-payer and an unseen-payer figure": "basis" in cols
            and "known_payer" in cols,
            "low-history payers route to a credit-control rule": "MIN_HISTORY" in worklist
            and "new customer" in worklist,
        },
        4: {
            "cost per chase, uplift per chase, cost of capital and the cost of a wasted chase are named": bool(
                _mentions(r"cost_per_chase|uplift_per_chase|cost of capital")
            ),
            "the assumptions are varied and the break-even is explicit": bool(
                _mentions(r"break_?even")
            ),
        },
        5: {
            "each retrain reports PSI, the base rate against the calibration rate, and top-decile calibration": (
                SRC / "monitoring.py"
            ).exists(),
            "with thresholds set from the drift measured in step 2": bool(monitor.get("thresholds"))
            and bool(monitor.get("threshold_provenance")),
        },
        6: {
            # Four clauses, one per thing the done_when names, because a single flag could be
            # satisfied by a protocol that had three of the four. Hardcoded False until phase A6
            # found the step mis-gated: the protocol is a document and needed no partner.
            "a rate primary endpoint": _json(B / "plans" / "trial.json")
            .get("protocol", {})
            .get("primary_endpoint", {})
            .get("measure", "")
            .startswith("share"),
            "value capped at the 95th percentile as an underpowered secondary": "underpowered"
            in _json(B / "plans" / "trial.json")
            .get("protocol", {})
            .get("secondary_endpoint", {})
            .get("status", ""),
            "randomisation within payer rather than between collectors": "payer"
            in _json(B / "plans" / "trial.json").get("protocol", {}).get("unit_of_assignment", ""),
            "at least three collections cycles": (
                _json(B / "plans" / "trial.json")
                .get("protocol", {})
                .get("duration", {})
                .get("minimum_cycles")
                or 0
            )
            >= 3,
        },
        7: {
            "the partner records contact events against invoices": False,
        },
        8: {
            "a small committed fixture derived from the real loaders": any(
                (TESTS / "fixtures").glob("*.parquet")
            ),
            "plus a minimum-AUC test": "AUC_FLOOR" in fixture_test,
            "run on every push": "pytest" in ci and "push" in ci,
        },
        9: {
            "Section 3.5 and the scorecard are rebuilt from hardening.json": "hardening.json"
            in behaviour,
            "M10 is reclassified as selection-dominated": "selection" in behaviour.lower(),
        },
        11: {
            "the work list can be built on either ordering": "ORDERINGS" in worklist
            or "rank_by" in worklist,
            "each ordering carries its cross-year evidence and the choice is recorded": bool(
                _json(B / "studies" / "ranking.json").get("decision")
            ),
        },
        12: {
            "the search is repeated over at least three seeds and two tuning years": (
                len(
                    _json(B / "studies" / "validation.json")
                    .get("search_repeats", {})
                    .get("seeds", [])
                )
                >= 3
                and len(
                    _json(B / "studies" / "validation.json")
                    .get("search_repeats", {})
                    .get("tuning_years", [])
                )
                >= 2
            ),
            "the effects are reported as spreads with a stated adoption decision": bool(
                _json(B / "studies" / "validation.json").get("adoption_decision")
            )
            and "min"
            in _json(B / "studies" / "validation.json")
            .get("search_repeats", {})
            .get("next_year_gain", {}),
        },
        13: {
            "a second copy exists off this machine, or the limit is stated in print": bool(
                _json(B / "data" / "provenance.json").get("retention")
            ),
        },
        14: {
            "the guard runs across every year of the series with intervals": len(
                _json(B / "studies" / "validation.json").get("payer_disjoint", {})
            )
            >= 5,
            "the trend is confirmed or dismissed in writing": bool(
                _json(B / "studies" / "validation.json").get("payer_identity_verdict")
            ),
        },
        15: {
            # Deliberately keyed to the *spread*, not to the existence of a second run. A single
            # extra draw reported as a point estimate would satisfy a laxer predicate while
            # repeating the mistake the step exists to correct.
            # Counts *real* ledgers, not ledger names. The first version counted distinct names,
            # and IBM's accounts-receivable sample would have ticked it -- but the project's own
            # manifest records IBM as demonstration data, "fine for feasibility, not for ...
            # commercial claims". The step was written on 16 October believing IBM qualified;
            # it does not, and the predicate was corrected on the 18th before any result existed
            # so that the correction could not be shaped by what the result turned out to be.
            "run on a second real invoice-level ledger": len(
                {
                    r.get("ledger")
                    for r in _json(B / "studies" / "transfer.json").get("draws", [])
                    if r.get("ledger") and r.get("real") is True
                }
            )
            >= 2,
            # Oklahoma's, by name. Design E added municipal cohort pairs on 19 October; counting
            # any draw with a year pair would let another ledger's years satisfy a clause about
            # Oklahoma's.
            "run across at least three Oklahoma year pairs": sum(
                1
                for r in _json(B / "studies" / "transfer.json").get("draws", [])
                if r.get("year_pair") and str(r.get("ledger", "")).startswith("Oklahoma")
            )
            >= 3,
            "the spread is reported rather than a single number": bool(
                _json(B / "studies" / "transfer.json").get("spread")
            ),
            "the direction is confirmed or withdrawn in writing": bool(
                _json(B / "studies" / "transfer.json").get("verdict")
            ),
        },
        16: {
            # The built document, not merely its generator. The first version of this predicate
            # checked that build_okseries_01.py existed, and read the step as done the moment the
            # source was written and before it had ever run -- a generator that crashed would
            # still have counted.
            "a document reports the series as its own result": any(
                DOCS.rglob("OKSeries-01-*.docx")
            ),
            "it is generated from drift.json and results.json": all(
                s in _read(BUILDERS / "build_okseries_01.py")
                for s in ("drift.json", "results.json")
            ),
            "F-6 is stated beside the numbers": "F-6" in _read(BUILDERS / "build_okseries_01.py"),
        },
        17: {
            # Either branch satisfies it: a copy made, or a decision recorded. What is not
            # allowed is neither, which is the state step 13 left behind.
            "the exposure is closed or formally accepted": bool(
                _json(B / "data" / "provenance.json").get("retention", {}).get("second_copy")
                or _json(B / "data" / "provenance.json")
                .get("retention", {})
                .get("decision_not_to_copy")
            ),
        },
        10: {
            # Four clauses, because the done_when names four capabilities. The first version was
            # one clause matching any of dvc, mlflow or optuna, which an unused import would have
            # satisfied -- and phase A5 declined two of those three on evidence, so a predicate
            # keyed to the tools would have read as failure where the capability was delivered.
            "raw data versioned": bool(_json(B / "data" / "provenance.json").get("files_checked")),
            "runs tracked": (SRC / "runs.py").exists() and (B / "records" / "runs.jsonl").exists(),
            "the hyperparameter search uses the rolling-origin objective": bool(
                _json(B / "studies" / "validation.json").get("search", {}).get("objective")
            ),
            "payer-disjoint evaluation is a pipeline stage rather than an audit script": (
                "b2b7_validate.py" in _read(SCRIPTS / "b2b7_pipeline.py")
                and bool(_json(B / "studies" / "validation.json").get("payer_disjoint"))
            ),
        },
        # The design stage. design.json resolves every address it carries and records its own
        # checks; tests/scripts/test_design.py resolves them again, so a predicate reading a
        # check here is reading something that is itself checked.
        18: {
            "every requirement cites the field, constant or test that set it, and every citation resolves": bool(
                reqs
            )
            and bool(design_checks.get("every_address_resolves"))
            and bool(design_checks.get("every_cited_test_exists")),
            "each is marked met, to be designed, or waiting on a partner": bool(reqs)
            and all(r.get("status") in ("met", "to design", "waits on a partner") for r in reqs),
        },
        19: {
            "every component names what it takes, what it gives, and what implements it or that it is new": bool(
                comps
            )
            and all(
                c.get("inputs")
                and c.get("outputs")
                and (c.get("implemented_by") or c.get("state") == "new")
                for c in comps
            ),
            "every implementing module exists": bool(
                design_checks.get("every_implementing_path_exists")
            ),
            "every requirement is served by at least one component": bool(
                design_checks.get("every_requirement_is_served")
            ),
            "Design 01 publishes the architecture with its data flow": any(
                DOCS.rglob("Design-01-*.docx")
            )
            and (REPORTS / "figures" / "b2b7" / "design" / "design1_architecture.png").exists(),
        },
        20: {
            "each decision states the options weighed, the measurement that chose and what would reverse it": bool(
                decisions
            )
            and bool(design_checks.get("every_decision_weighs_options")),
            "every measurement a decision cites resolves": bool(decisions)
            and bool(design_checks.get("every_address_resolves")),
        },
        21: {
            "the owner's choice of delivery surface is recorded in design.json": bool(
                design.get("delivery", {}).get("owner_choice")
            ),
        },
        22: {
            "each component that is new, moves or extends has an interface, the tests that will prove it and the requirement it serves": bool(
                changed
            )
            and all(c.get("interface") and c.get("tests") and c.get("serves") for c in changed),
        },
        23: {
            "every requirement traces to a component and to a test, written or planned": bool(
                design.get("traceability", {}).get("complete")
            ),
            "a review of the design against the requirements finds nothing untraced": design.get(
                "review", {}
            ).get("untraced")
            == [],
        },
        24: {
            "every flaw says what goes wrong, how badly and where": bool(flaws)
            and all(
                f.get("what_goes_wrong") and f.get("severity") and f.get("where") for f in flaws
            ),
            "every flaw is fixed, mitigated with its residual stated, or accepted with its reason": bool(
                flaws
            )
            and bool(design_checks.get("every_flaw_is_answered")),
            "the design review checks that every flaw is answered": any(
                c.get("id") == "RV-8" and c.get("verdict") == "PASS"
                for c in design.get("review", {}).get("checks", [])
            ),
        },
        25: {
            "Design 03 is built": any(DOCS.rglob("Design-03-*.docx")),
            "it covers users, journeys, sequence, store, settings, qualities, tests, deployment and terms": all(
                design.get(k)
                for k in (
                    "users",
                    "journeys",
                    "sequence",
                    "store_layout",
                    "config",
                    "nfrs",
                    "test_strategy",
                    "deployment",
                    "glossary",
                )
            ),
            "every setting's default names a source that resolves": bool(design.get("config"))
            and all(c.get("source_value") is not None for c in design.get("config", [])),
        },
        # Step 26 built the cycle's parts as the design stage specified them. Phase D2 later added
        # parts around the cycle (C-11 to C-13) and planned tests for its own build (step 39);
        # read against those, step 26 went from done to not done on 26 October without anything
        # it built changing -- so it measures the cycle's parts and the tests planned for it.
        26: {
            "every changed component exists where its specification says": bool(cycle_parts)
            and all(
                (PROJECT_ROOT / m).exists()
                for c in cycle_parts
                for m in re.findall(r"src/[\w/]+\.py", c.get("module", ""))
            ),
            "every planned test is written in the file its specification names": bool(cycle_parts)
            and all(
                re.search(rf"^def {t['name']}\(", _read(PROJECT_ROOT / t["file"]), re.M)
                for c in cycle_parts
                for t in c.get("tests", [])
                if not t.get("revision")
            ),
        },
        27: {
            "the cycle runs over a generated series and a replayed real one": all(
                len(simulation.get(k, {}).get("cycles", [])) >= 12 for k in ("synthetic", "replay")
            ),
            "the scheduler's decisions follow the runbook's rules at every cycle": bool(
                simulation.get("decisions_follow_the_rules")
            ),
            "the edge over sorting by size is measured cycle by cycle": all(
                all("edge_over_size" in c for c in simulation.get(k, {}).get("cycles", []))
                and simulation.get(k)
                for k in ("synthetic", "replay")
            ),
            "the trial's analysis recovers an effect planted at Trial 01's assumed size": bool(
                simulation.get("trial", {}).get("recovers_the_planted_effect")
            ),
            "the results are published": any(DOCS.rglob("Simulation-01-*.docx")),
        },
        28: {
            "every document and register is indexed": bool(assistant.get("index"))
            and assistant.get("index", {}).get("documents_indexed", 0)
            >= len(list(DOCS.rglob("*.docx"))) - 1
            and assistant.get("index", {}).get("registers_indexed", 0) >= 20,
            "retrieval is measured on questions with known answers": bool(
                measured.get("development_questions", {}).get("retrieval")
            ),
            "answers cite the documents and register fields they rest on": bool(
                assistant.get("answers_cite_their_sources")
            ),
            "it runs offline as retrieval, and with Claude when a key is set": (
                (SRC / "assistant" / "rag.py").exists()
                and bool(assistant.get("modes", {}).get("retrieval_only"))
            ),
            "nothing but the project's own published material is sent": bool(
                assistant.get("corpus", {}).get("only_published_material")
            ),
        },
        29: {
            "every file a commit would hold opens as its kind": bool(
                files.get("integrity", {}).get("files_checked")
            )
            and bool(files["integrity"].get("all_open")),
            "each class of compressed file is measured against how it was stored before, and reads back unchanged": bool(
                files.get("compression")
            )
            and all(c.get("lossless") and c.get("bytes_compared") for c in files["compression"]),
            "the raw data stays verified against its manifest": bool(
                files.get("raw_data", {}).get("verified_against_the_manifest")
            ),
        },
        30: {clause: written(tests) for clause, tests in EQUIVALENCE_TESTS.items()},
        31: {
            "the assistant writes its own questions and chooses its retrieval settings on them": bool(
                round_one.get("questions", {}).get("used")
            )
            and bool(round_one.get("candidates")),
            "the settings are confirmed on files it never trained on": bool(
                round_one.get("questions", {}).get("held_out_sources")
            )
            and bool(round_one.get("held_out", {}).get("chain")),
            "it adopts nothing the sealed questions say is worse": bool(round_one.get("sealed"))
            and (
                round_one.get("adopted", {}).get("is_default_retrieval", False)
                or all(round_one["sealed"].get("no_worse_on", {}).values())
            )
            and not (
                round_one.get("abstention_gate", {}).get("adopted")
                and round_one["abstention_gate"].get("sealed_questions_turned_away")
            ),
            "a question carrying a secret or pasted data is never sent": bool(guards.get("probes"))
            and bool(guards.get("no_probe_was_sent")),
            "every answer's citations and figures are checked against the passages sent": bool(
                guards.get("output_checks")
            )
            and all(guards["output_checks"].values()),
        },
        32: {
            "a correct result is defined part by part, each part decided by a rule": (
                SRC / "assistant" / "evaluation.py"
            ).exists()
            and set(definition.get("a_correct_result", {}))
            >= {"evidence", "answer", "supported", "faithful", "unanswerable"},
            "every piece of gold is checked to resolve in the record as it stands": written(
                DEFINITION_TESTS
            ),
            "a sealed set, written before any change, is kept apart from the development set": definition.get(
                "sets", {}
            )
            .get("sealed", {})
            .get("questions", 0)
            > 0
            and definition.get("sets", {}).get("development", {}).get("questions", 0) > 0,
            "step 28's measure and the precise one are reported side by side": bool(
                definition.get("old_and_new")
            ),
            "retrieval and answers are measured on both sets by the precise definition": all(
                measured.get(s, {}).get(k)
                for s in ("development", "sealed")
                for k in ("retrieval", "answers")
            ),
        },
        33: {
            "the assistant reads its own answer from the passages, or declines": (
                SRC / "assistant" / "answer.py"
            ).exists()
            and "declined_when_unanswerable" in measured.get("sealed", {}).get("answers", {}),
            "its answer model is fitted on questions it writes, sealed against every protected question, and confirmed on files it never saw": bool(
                answer_training.get("questions", {}).get("used")
            )
            and bool(answer_training.get("questions", {}).get("held_out_files"))
            and bool(answer_training.get("fits"))
            and written(SEAL_TESTS),
            "retrieval and the answer step are chosen on the development set alone": bool(
                training.get("retrieval", {}).get("candidates")
            )
            and bool(answer_training.get("development"))
            and written(SEAL_TESTS[-1:]),
            "nothing is adopted that the sealed set says is worse": bool(training.get("sealed"))
            and (
                training.get("adopted", {}).get("is_default", False)
                or all(training["sealed"].get("no_worse_on", {}).values())
            ),
            "the assistant's own answer leads without Claude and is recorded beside Claude's": bool(
                assistant.get("answers_cite_their_sources")
            )
            and bool(guards.get("system_prompt_leads_with_the_answer_or_declines"))
            and written(RECORDED_TESTS),
        },
        34: {
            **{
                clause: (SRC / "gui" / "model.py").exists() and written(tests)
                for clause, tests in WINDOW_TESTS.items()
            },
            "the README says how to open it": "-m shironeko.gui" in _read(REPO_ROOT / "README.md"),
        },
        35: {
            "the window and the record assistant are components of the design, built, each serving requirements a written test proves": all(
                any(c.get("id") == cid and c.get("built") for c in comps)
                for cid in ("C-11", "C-12")
            )
            and sorted(
                r["id"]
                for r in reqs
                if r.get("id") in BROUGHT_IN and r.get("status") == "met" and r.get("proven_by")
            )
            == sorted(BROUGHT_IN),
            "the owner's choice of the window is a decision of its own, recorded in their words": any(
                d.get("id") == "D-14" and d.get("owner") for d in decisions
            )
            and bool(design.get("owner_choices", {}).get("D-14", {}).get("in_their_words")),
            "how the record assistant answers without Claude is a decision with its evidence": any(
                d.get("id") == "D-15" and d.get("evidence") for d in decisions
            ),
        },
        36: {
            "the navigator is specified: its interface, what it refuses and the tests that will prove it": any(
                c.get("id") == "C-13" and c.get("interface") and c.get("refuses") and c.get("tests")
                for c in comps
            ),
            "its catalogue holds the window's actions and says which write": any(
                a.get("writes") for a in navigator.get("catalogue", [])
            ),
            "a correct route is defined part by part, and the definition is tested": (
                SRC / "assistant" / "navigation.py"
            ).exists()
            and written(NAVIGATION_TESTS),
            "a development and a sealed set were written before it, the sealed set's digest recorded": all(
                navigator.get("sets", {}).get(k) for k in ("development", "sealed", "sealed_sha256")
            ),
            "it chooses only from the catalogue, and runs nothing that writes": {"D-16", "D-17"}
            <= {d.get("id") for d in decisions},
        },
        37: {
            "the new parts were checked for flaws": any(f.get("revision") == "D2" for f in flaws),
            "every flaw found is fixed by a rule and a planned test where it lives, or accepted with its reason": bool(
                design_checks.get("every_flaw_is_answered")
            )
            and any(
                c.get("id") == "RV-8" and c.get("verdict") == "PASS"
                for c in design.get("review", {}).get("checks", [])
            ),
        },
        38: {
            "the review finds nothing untraced, and every check the design runs passes": design.get(
                "review", {}
            ).get("findings")
            == 0
            and design.get("review", {}).get("untraced") == []
            and bool(design_checks)
            and all(v for v in design_checks.values() if isinstance(v, bool)),
            "Design 04 is built": _built("Design-04"),
            "the README says what phase D2 designed": "Design 04" in _read(REPO_ROOT / "README.md"),
        },
        39: {
            "every test phase D2 planned is written": revision.get("planned_tests", 0) > 0
            and revision.get("planned_tests_written") == revision.get("planned_tests"),
            "the navigator is measured on its sealed requests by the definition written before it": bool(
                navigator.get("measured")
            ),
            "the window shows a trial's held invoices and logs contacts the trial reads": written(
                TRIAL_WINDOW_TESTS
            ),
        },
        40: {
            "feasibility is rechecked dimension by dimension, each verdict decided by a rule over the registers": bool(
                audit4.get("feasibility")
            )
            and all(f.get("verdict") and f.get("evidence") for f in audit4["feasibility"])
            and written(AUDIT4_TESTS[:2]),
            "growth is sized where the registers allow, and marked unmeasured where they do not": bool(
                audit4.get("growth", {}).get("levers")
            )
            and bool(audit4["growth"].get("unmeasured")),
            "every disadvantage carries its evidence, a severity and what would mitigate it": bool(
                audit4.get("disadvantages")
            )
            and written(AUDIT4_TESTS[2:]),
            "Audit 04 is published": _built("Audit-04"),
        },
        41: {
            "every disadvantage Audit 04 records has a method, with what it needs and whether it can start today": bool(
                mitigation.get("counts", {}).get("every_disadvantage_has_a_method")
            )
            and written(MITIGATION_TESTS[:2]),
            "the effects are sized from their sources where the registers allow": bool(
                mitigation.get("sizes")
            )
            and written(MITIGATION_TESTS[2:3]),
            "the order of work puts what can start today first, most severe first": bool(
                mitigation.get("order_of_work", {}).get("startable_today")
            )
            and written(MITIGATION_TESTS[3:]),
            "Mitigation 01 is published": _built("Mitigation-01"),
        },
        42: {
            "the RAG pipeline is measured on a real open database, lookups and computations apart": {
                "lookup",
                "aggregate",
                "global",
            }
            <= set(chatbot.get("experiment", {}).get("by_kind", {}))
            and written(CHATBOT_TESTS[:1]),
            "each dimension of the conversion is decided by a rule over the measurement": bool(
                chatbot.get("dimensions")
            )
            and written(CHATBOT_TESTS[1:2]),
            "the register quotes none of the questions it asked": written(CHATBOT_TESTS[2:]),
            "Feasibility 03 is published": _built("Feasibility-03"),
        },
        43: {
            "the chat and its query tool are specified: their interfaces, what they refuse and the tests that will prove them": all(
                any(
                    c.get("id") == cid
                    and c.get("interface")
                    and c.get("refuses")
                    and c.get("tests")
                    for c in comps
                )
                for cid in ("C-14", "C-15")
            ),
            "the router's rules are written in order, each naming the part that answers": bool(
                ui.get("chat", {}).get("routes")
            )
            and written(UI_TESTS[4:5]),
            "what Claude is sent of a ledger is decided -- the schema and the question, never a row": any(
                d.get("id") == "D-19" for d in decisions
            )
            and "never a row" in ui.get("chat", {}).get("schema", {}).get("sent_to_claude", ""),
            "the requirements the phase adds trace to a component and a test": bool(
                d3.get("requirements")
            )
            and all(
                x.get("components") and (x.get("tests_written") or x.get("tests_planned"))
                for x in design.get("traceability", {}).get("rows", [])
                if x.get("requirement") in d3["requirements"]
            ),
        },
        44: {
            "every screen is specified with the model functions it calls, and every call resolves": len(
                ui.get("screens", [])
            )
            >= 7
            and bool(ui.get("model_functions", {}).get("every_call_resolves"))
            and written(UI_TESTS[2:3]),
            "every text pair passes contrast": bool(
                ui.get("tokens", {}).get("every_text_pair_passes")
            )
            and written(UI_TESTS[3:4]),
            "the logic the window calls is fingerprinted and unchanged, every module accounted for, and a test holds it": bool(
                ui.get("contract", {}).get("every_frozen_module_is_unchanged")
            )
            and bool(ui.get("contract", {}).get("every_module_is_classified"))
            and written(UI_TESTS[:2]),
            "the home screen, the guided cycle, the result and the chat are drawn": all(
                (PROJECT_ROOT / ui.get("wireframes", {}).get(k, "missing")).exists()
                for k in ("home", "guide", "results", "chat")
            ),
        },
        45: {
            "the new parts were checked for flaws": any(f.get("revision") == "D3" for f in flaws),
            "every flaw found is fixed by a rule and a planned test, or mitigated with its residual stated": bool(
                design_checks.get("every_flaw_is_answered")
            )
            and any(
                c.get("id") == "RV-8" and c.get("verdict") == "PASS"
                for c in review.get("checks", [])
            ),
            "the review finds nothing untraced, and every check the design runs passes": reviewed_clean,
            "Design 05 is built": _built("Design-05"),
            "the README says what phase D3 designed": "Design 05" in _read(REPO_ROOT / "README.md"),
        },
        46: {
            "every test phase D3 planned is written": d3.get("planned_tests", 0) > 0
            and d3.get("planned_tests_written") == d3.get("planned_tests"),
            "the chat answers Feasibility 03's questions: lookups from rows, every computation by a query, right": chat.get(
                "feasibility_03", {}
            ).get("lookups_right_share")
            == 1.0
            and chat.get("feasibility_03", {}).get("computations_right_share") == 1.0,
            "the chat and the query tool are new modules, and no logic module has changed": (
                SRC / "assistant" / "chat.py"
            ).exists()
            and (SRC / "assistant" / "query.py").exists()
            and bool(ui.get("contract", {}).get("every_frozen_module_is_unchanged")),
        },
        47: {
            "the whole design was read against the application, and every flaw found is answered": any(
                f.get("revision") == "D4" for f in flaws
            )
            and bool(design_checks.get("every_flaw_is_answered")),
            "the window's inputs are counted against every journey": bool(
                ui.get("inputs", {}).get("coverage")
            )
            and ui.get("inputs", {}).get("gaps_d4_closes", 0) > 0,
        },
        48: {
            "the readers, the launcher and the chat's training are specified: interfaces, refusals and tests": all(
                any(
                    c.get("id") == cid
                    and c.get("interface")
                    and c.get("refuses")
                    and c.get("tests")
                    for c in comps
                )
                for cid in ("C-16", "C-17", "C-18")
            ),
            "the window's motion is designed, every animation with its still form": bool(
                ui.get("motion", {}).get("every_animation_has_a_still_form")
            ),
            "the chat's definition and its two sets were written before the chat, the sealed digest recorded": bool(
                design_checks.get("the_chats_sealed_phrasings_are_the_ones_written")
            )
            and written(CHAT_SET_TESTS),
            "the review finds nothing untraced, and every check the design runs passes": reviewed_clean,
            "Design 06 is built": _built("Design-06"),
            "the README says what phase D4 designed": "Design 06" in _read(REPO_ROOT / "README.md"),
        },
        49: {
            "the open ledgers that pass the rules are held, each with its query, licence and checksum": bool(
                open_ledgers.get("datasets")
            )
            and all(
                v.get("sha256") and v.get("licence") and v.get("query")
                for v in open_ledgers.get("datasets", {}).values()
            ),
            "what else was found, and why it was left, is recorded": bool(
                open_ledgers.get("not_acquired")
            ),
            "every ledger held is listed for the chat's training": len(
                ui.get("training", {}).get("ledgers", [])
            )
            >= 4,
        },
        50: {
            "every test phase D4 planned is written": d4.get("planned_tests", 0) > 0
            and d4.get("planned_tests_written") == d4.get("planned_tests"),
            "the cycle reads every supported type": (SRC / "data" / "readers.py").exists()
            and written(READER_TESTS),
            "the launcher opens the window from its own folder, and logs": (
                REPO_ROOT / "Shironeko.cmd"
            ).exists()
            and written(LAUNCHER_TESTS),
        },
        51: {
            "the chat is measured on development and sealed sets by the definition written before it": bool(
                chat.get("development")
            )
            and bool(chat.get("sealed"))
            and written(CHAT_TRAINING_TESTS[:1]),
            "nothing the sealed questions say is worse is adopted": bool(chat.get("gate"))
            and written(CHAT_TRAINING_TESTS[1:2]),
            "no question is written to a register or a document": written(CHAT_TRAINING_TESTS[2:]),
        },
        52: {
            "gate G3 is recorded as answered by the owner": plan_gates.get("G3", {})
            .get("answered", {})
            .get("by")
            == "the owner",
            "steps 1 and 7 are retired, not left waiting": {1, 7} <= set(RETIRED)
            and not ({1, 7} & set(BLOCKED)),
            "the registers read the gate closed": closure.get("status_of_the_gate", "").startswith(
                "closed"
            ),
            "the README leads with the Oklahoma series, with whether chasing changes a payment date named as the one claim not made": "| **Headline** |"
            in readme
            and "the one claim the project does not make" in readme,
        },
        53: {
            "every public invoice ledger held is run through the reader's own evaluation": bool(
                public.get("ledgers")
            )
            and held_ledgers <= set(public.get("ledgers", {})),
            "each with its lead over sorting by size and a 95 % interval, and a ledger that cannot be evaluated says why": bool(
                public.get("ledgers")
            )
            and all(
                (
                    v.get("evaluated")
                    and v["lead_over_size"]["late_value_reached"].get("interval_95")
                    and v["lead_over_size"]["late_invoices_found"].get("interval_95")
                )
                or (not v.get("evaluated") and bool(v.get("refused")))
                for v in public.get("ledgers", {}).values()
            ),
            "tests hold the study": written(PUBLIC_LEDGER_TESTS),
            "Feasibility 04 is built": _built("Feasibility-04"),
        },
        54: {
            "FY2008 to FY2016 are held with a checksum on every file": {
                int(f["fiscal_year"]) for f in older_files
            }
            == set(range(2008, 2017))
            and all(f.get("sha256") for f in older_files),
            "each year's comparability is decided by rules fixed before it was read": bool(
                long_series.get("rules")
            )
            and {c["fiscal_year"] for c in long_series.get("comparability", [])}
            == set(range(2008, 2022))
            and not any(f.get("layout") == "unread" for f in series.get("files", [])),
            "the long series is studied apart from the five-year one, which is unchanged": bool(
                long_series.get("decay_by_model_age_years")
            )
            and series.get("comparable_years") == [2017, 2018, 2019, 2020, 2021],
            "tests hold it": written(LONG_SERIES_TESTS),
            "OKSeries 02 is built": _built("OKSeries-02"),
        },
        55: {
            "every place is recorded with what it is asked, what it shows, and what it holds and does not show": len(
                viz_check.get("places", [])
            )
            == 5
            and all(
                p.get("asked") and p.get("shows_today") and p.get("holds_and_does_not_show")
                for p in viz_check.get("places", [])
            ),
            "the run report's fields the window does not show are read from its own cards": bool(
                viz_check.get("shown_on_cards_today")
            )
            and bool(viz_check.get("not_shown_today"))
            and set(viz_check.get("not_shown_today", []))
            <= set(viz_check.get("run_report_fields", [])),
            "the check is drawn from real cycles, one of them with its edge measured": len(
                viz_cycles
            )
            >= 2
            and any(c.get("edge_measured") for c in viz_cycles),
        },
        56: {
            "every chart answers one question from figures the window already holds, and every rule the catalogue keeps holds": bool(
                viz.get("charts")
            )
            and bool(viz.get("rules"))
            and all(v for v in viz.get("rules", {}).values() if isinstance(v, bool))
            and not viz.get("rules", {}).get("unresolved_addresses")
            and written(VIZ_TESTS),
            "the palette is the one measured for colour-blind separation and contrast": viz.get(
                "palette_is_the_validated_one"
            )
            is True
            and bool(viz.get("validation", {}).get("runs")),
            "the charts are specified as a part of the design: interface, refusals and tests": any(
                c.get("id") == "C-19" and c.get("interface") and c.get("refuses") and c.get("tests")
                for c in comps
            ),
            "wireframes are drawn from the real cycles": bool(viz.get("wireframes"))
            and all((REPORTS / p).exists() for p in viz.get("wireframes", {}).values())
            and len(viz_cycles) > 0,
            "the review finds nothing untraced, and every check the design runs passes": reviewed_clean,
            "Design 07 is built": _built("Design-07"),
            "the README says what phase D5 designed": "Design 07" in readme,
        },
        57: {
            "every test phase D5 planned is written": d5.get("planned_tests", 0) > 0
            and d5.get("planned_tests_written") == d5.get("planned_tests"),
            "the charts are a view module of their own, and no logic module has changed": (
                SRC / "gui" / "charts.py"
            ).exists()
            and bool(ui.get("contract", {}).get("every_frozen_module_is_unchanged")),
        },
        58: {
            "both themes' colours are recorded by role, and every pair of text and background passes in each": set(
                viz.get("window_themes", {}).get("tokens", {})
            )
            == {"light", "dark"}
            and len(viz.get("window_themes", {}).get("pairs", [])) >= 10
            and viz.get("window_themes", {}).get("every_pair_passes_in_both") is True,
            "the charts' dark palette is measured on the dark surface, and the light one measured there and set aside": viz.get(
                "palette_dark_is_the_validated_one"
            )
            is True
            and any(
                r.get("verdict") == "FAIL" for r in viz.get("validation_dark", {}).get("runs", [])
            )
            and any(
                r.get("verdict") == "PASS" for r in viz.get("validation_dark", {}).get("runs", [])
            ),
            "the decisions left open after D5 are each made, with why, and none is still the owner's": bool(
                viz.get("needs_a_logic_change")
            )
            and all(x.get("decided") for x in viz.get("needs_a_logic_change", []))
            and viz.get("for_the_owner") == []
            and all(x.get("in_their_words") for x in viz.get("delegated_by_the_owner", []))
            and len(viz.get("delegated_by_the_owner", [])) == 2,
        },
        59: {
            "the dark theme and the curve are specified in the parts that draw them: interface, rules and planned tests": all(
                any(
                    c.get("id") == cid
                    and any(t.get("revision") == "D6" for t in c.get("tests", []))
                    and any(word in str(c.get("interface")) for word in words)
                    for c in comps
                )
                for cid, words in (
                    ("C-11", ("theme",)),
                    ("C-19", ("depth_curve",)),
                    ("C-6", ("by_depth",)),
                )
            ),
            "the owner's decision is recorded in their words, and the delegated one with the words that delegated it": bool(
                design.get("owner_choices", {}).get("D-29", {}).get("in_their_words")
            )
            and any(
                d.get("id") == "D-30" and d.get("delegated", {}).get("in_their_words")
                for d in design.get("decisions", [])
            ),
            "the curve is in the catalogue, and every rule the catalogue keeps holds": any(
                c.get("id") == "V-14" for c in viz.get("charts", [])
            )
            and all(v for v in viz.get("rules", {}).values() if isinstance(v, bool))
            and written(VIZ_DARK_TESTS),
            "the review finds nothing untraced, and every check the design runs passes": reviewed_clean,
            "Design 08 is built": _built("Design-08"),
            "the README says what phase D6 designed": "Design 08" in readme,
        },
        60: {
            "every test phase D6 planned is written": d6.get("planned_tests", 0) > 0
            and d6.get("planned_tests_written") == d6.get("planned_tests"),
            "the themes are a view module of their own, and no frozen module has changed": (
                SRC / "gui" / "theme.py"
            ).exists()
            and bool(ui.get("contract", {}).get("every_frozen_module_is_unchanged")),
        },
        62: {
            "every gap the check of the problem statement left has its methods, each with its evidence named and of a stated kind": bool(
                methods.get("methods_by_gap")
            )
            and all(methods.get("methods_by_gap", {}).values())
            and written(METHODS_TESTS[:3]),
            "the real-time methods are named, and what each needs and whether it can start today": any(
                x.get("real_time") for x in methods.get("methods", [])
            )
            and all("needs" in x and "startable_today" in x for x in methods.get("methods", [])),
            "the project's own figures are recomputed where a method changes their inputs, by the cost model as it stands": bool(
                methods.get("numbers", {}).get("cash_breakeven_by_chase")
            )
            and written(METHODS_TESTS[3:]),
            "Methods 01 is published": _built("Methods-01"),
        },
        64: {
            "one assistant is designed -- its requirements, its part, its decisions with the owner's two in their own words, and the flaws it was checked for, each answered": all(
                r in {x.get("id") for x in design.get("requirements", [])}
                for r in ("R-54", "R-55", "R-56", "R-57", "R-58")
            )
            and any(c.get("id") == "C-20" and c.get("tests") for c in design.get("components", []))
            and all(
                design.get("owner_choices", {}).get(d, {}).get("in_their_words")
                for d in ("D-34", "D-35")
            )
            and any(r.get("id") == "D7" for r in design.get("revisions", []))
            and bool(design.get("checks", {}).get("every_flaw_is_answered")),
            "Design 09 is published": _built("Design-09"),
        },
        65: {
            "the one assistant's definition and its fresh sealed set are written, and the set is the one the design fingerprinted": (
                SRC / "assistant" / "one_sets.py"
            ).exists()
            and bool(
                design.get("checks", {}).get("the_one_assistants_sealed_set_is_the_one_written")
            ),
            "every sealed item is under half the content words of every other set's, on ledgers no development case uses": design.get(
                "one_assistant", {}
            ).get("sealed_items_at_or_over_half")
            == 0
            and bool(design.get("one_assistant", {}).get("sealed_ledgers_apart_from_development")),
        },
        66: {
            "one assistant answers every message through one entry point, choosing the skill by one intent model fitted on every part's development set, the safety rules kept as rules": (
                SRC / "assistant" / "one.py"
            ).exists()
            and written(ONE_TESTS),
            "no frozen module has changed": bool(
                ui.get("contract", {}).get("every_frozen_module_is_unchanged")
            ),
        },
        67: {
            "the fresh sealed set has been read once, with the parts measured beside the assistant on the same cases": bool(
                one.get("sealed", {}).get("assistant")
            )
            and bool(one.get("sealed", {}).get("parts")),
            "the assistant takes a part's place only on the kinds where it equals or beats it": bool(
                one.get("gate", {}).get("by_kind")
            )
            and written(ONE_GATE_TESTS),
            "what the build and the reading found is recorded and answered, and a change to the code since the reading is said": all(
                any(f.get("id") == i and f.get("answer") for f in design.get("flaws", []))
                for i in ("FL-78", "FL-79", "FL-80", "FL-81", "FL-82")
            )
            and bool(one.get("sealed", {}).get("since_reading"))
            == bool(one.get("sealed", {}).get("changed_since_reading")),
        },
        68: {
            "the model was fitted again on the corrected cases and the sealed set read a second time, on the owner's word, with round one kept beside it as it was read": one.get(
                "intent", {}
            ).get("round", 0)
            >= 2
            and one.get("sealed", {}).get("round", 0) >= 2
            and bool(one.get("sealed", {}).get("read_because", {}).get("in_the_owners_words"))
            and [r.get("round") for r in one.get("previous_rounds", [])][:1] == [1],
            "what the two rounds side by side found is recorded and answered -- the case the clock counted right, typed beside the reading with its figures without it -- and no figure of a stage moves with the clock": all(
                any(f.get("id") == i and f.get("answer") for f in design.get("flaws", []))
                for i in ("FL-83", "FL-84", "FL-85")
            )
            and any(k.get("without_them") for k in one.get("sealed", {}).get("known_since", []))
            and bool(chat.get("known_since"))
            and written(ONE_ROUND_TWO_TESTS),
        },
        63: {
            "beside each list the cycle writes its follow-ups -- the invoices to remind before they fall due, the likeliest to be paid late first, and the overdue ones with the statutory sums the Act gives -- each saying what it rests on, and sends nothing": (
                SRC / "followups.py"
            ).exists()
            and written(FOLLOWUP_TESTS),
            "the window shows them as a third view of a cycle's result, as the cycle wrote them": written(
                FOLLOWUP_WINDOW_TESTS
            ),
            "the gap is recorded and answered, on the owner's decision in their own words": any(
                f.get("id") == "FL-72" and f.get("answer") == "fixed" and f.get("tests")
                for f in design.get("flaws", [])
            )
            and bool(design.get("owner_choices", {}).get("D-32", {}).get("in_their_words")),
            "no frozen module has changed": bool(
                ui.get("contract", {}).get("every_frozen_module_is_unchanged")
            ),
        },
        61: {
            "every chart Design 07 gave a read-out reads its marks out on hover, each read-out its mark's own row of the chart's table": written(
                HOVER_TESTS
            ),
            "the flaw that left them out is recorded and answered": any(
                f.get("id") == "FL-71" and f.get("answer") == "fixed" and f.get("tests")
                for f in design.get("flaws", [])
            ),
            "no frozen module has changed": bool(
                ui.get("contract", {}).get("every_frozen_module_is_unchanged")
            ),
        },
    }


# Why a step cannot start. Kept apart from a step that could start and has been put off, because
# the two answer different questions and conflating them made the register report no next phase
# at all once phase A4 closed: A5 is a choice, not a blockage.
BLOCKED = {
    # 1 and 7 are not here any more: they waited on a partner until 2 November 2026, when the owner
    # judged that none was in prospect and answered gate G3. Nothing is awaited now, so they are
    # retired below rather than blocked.
    # 6 is not here any more: its done_when is a protocol document -- a rate primary endpoint, a
    # capped value secondary, within-payer randomisation, three cycles -- and that can be written
    # and reviewed before a partner exists. Only running it needs one, which is step 7.
    # Step 15 is no longer here. On 18 October its last clause -- a second *real* invoice-level
    # ledger -- was recorded as waiting on the partner, because IBM's sample is demonstration
    # data and nothing else was held. On 19 October Feasibility 02 found three real municipal
    # ledgers and design E met the clause on them, without the clause being rewritten: the bar
    # stayed where it was and new evidence cleared it. The predicate is unchanged.
    # 21 is not here any more: on 21 October the owner chose the local batch tool, and the choice
    # is recorded in design.json, which is what the step's predicate reads.
}
# Startable today, and deliberately not started.
DEFERRED = {
    10: "deferred by Audit 02 (S-5): hygiene, ranked below the items that carry risk",
    # 17 is not here any more. Deferred by the owner on 19 October 2026 and again on 30 October --
    # 'I will make the copy of everything at once when it's done' -- it was carried out on
    # 2 November, once the work was done: the owner made a folder on their own drive, the raw data
    # was copied there, and b2b7_retention.py --copy-to verified and recorded the two files no
    # publisher will serve again. Its clause reads that record, so it measures done.
}


# Steps that will not be done, by the owner's decision: not blocked, because nothing is awaited,
# and not deferred, because nothing will pick them up. On 2 November 2026 the owner judged a
# partner out of reach and took the no-partner branch Closure 01 had written in advance, so the
# two steps only a partner could do were retired with the gate.
RETIRED = {
    1: "retired by the owner on 2 November 2026 -- 'i don't think i can get a partner, so we should continue with the public information': no partner ledger will come, so gate G3 is answered and the no-partner branch taken (Closure 01)",
    7: "retired by the owner on 2 November 2026, with step 1: without a partner nobody records contact events, so whether chasing changes a payment date (S-7) stays the one claim the project does not make",
}


def step_status() -> dict[int, dict]:
    """Measured status per roadmap step: done, part done or not done, with the clauses."""
    out = {}
    for sid, parts in clauses().items():
        status = (
            "done" if all(parts.values()) else ("part done" if any(parts.values()) else "not done")
        )
        out[sid] = {
            "status": status,
            "clauses": parts,
            "unmet": [k for k, v in parts.items() if not v],
            "phase": PHASE_OF_STEP.get(sid),
            "blocked": BLOCKED.get(sid, ""),
            "deferred": DEFERRED.get(sid, ""),
            "retired": RETIRED.get(sid, ""),
        }
    return out


def phase_status() -> dict[str, dict]:
    """A phase is done when every step in it is. Derived, so it cannot disagree with the steps."""
    steps = step_status()
    phases: dict[str, dict] = {}
    for sid, s in steps.items():
        ph = s["phase"]
        if not ph:
            continue
        phases.setdefault(ph, {"steps": [], "statuses": []})
        phases[ph]["steps"].append(sid)
        phases[ph]["statuses"].append(s["status"])
    for rec in phases.values():
        st = rec.pop("statuses")
        # Blocked and deferred are judged on the steps that remain, not on all of them. The first
        # version asked whether *every* step in a phase was blocked, so a phase with one step done
        # and the rest waiting on a partner read as startable: B2 carried step 6 done and step 7
        # partner-gated, and the summary named B2 as the next phase for days while nothing in it
        # could be advanced. Found on 18 October by reasoning about step 15, whose last clause
        # needs a second real ledger -- which is to say a partner -- and which would have made
        # phase A7 read as startable for ever once its other two steps were done.
        remaining = [sid for sid, s in zip(rec["steps"], st, strict=True) if s != "done"]
        rec["steps"] = sorted(rec["steps"])
        rec["status"] = (
            "done"
            if all(s == "done" for s in st)
            else ("part done" if any(s != "not done" for s in st) else "not done")
        )
        rec["remaining"] = sorted(remaining)
        rec["blocked"] = bool(remaining) and all(BLOCKED.get(s) for s in remaining)
        rec["deferred"] = bool(remaining) and all(DEFERRED.get(s) for s in remaining)
        rec["retired"] = bool(remaining) and all(RETIRED.get(s) for s in remaining)
    return dict(sorted(phases.items()))


def summary() -> dict:
    steps, phases = step_status(), phase_status()
    return {
        "measured": str(__import__("datetime").date.today()),
        "steps_done": sorted(s for s, v in steps.items() if v["status"] == "done"),
        "steps_part_done": sorted(s for s, v in steps.items() if v["status"] == "part done"),
        "steps_not_done": sorted(s for s, v in steps.items() if v["status"] == "not done"),
        "phases_done": [p for p, v in phases.items() if v["status"] == "done"],
        "phases_open": [p for p, v in phases.items() if v["status"] != "done"],
        "phases_blocked": [p for p, v in phases.items() if v["blocked"]],
        "steps_retired": sorted(
            s for s, v in steps.items() if v["retired"] and v["status"] != "done"
        ),
        "phases_retired": [p for p, v in phases.items() if v["retired"]],
        "phases_deferred": [
            p for p, v in phases.items() if v.get("deferred") and v["status"] != "done"
        ],
        # The next phase that could actually be started: open, and not waiting on anybody. One
        # whose remaining steps were all put off by choice comes last rather than first -- once
        # the owner deferred step 17, phase A7 kept reading as next while the design stage was
        # the work actually under way.
        "next_phase": next(
            (
                p
                for p, v in sorted(phases.items(), key=lambda kv: bool(kv[1].get("deferred")))
                if v["status"] != "done" and not v["blocked"] and not v["retired"]
            ),
            None,
        ),
    }


# --------------------------------------------------------------------------- the lifecycle
#
# The phases above are how the work was scheduled; the stages are what it answered, in the
# owner's terms. They do not line up one to one, because the project did not run as a waterfall:
# a prototype was built on 20 September before most of the requirements existed, and Track A's
# phases answered data, requirement and validation questions in whatever order the evidence
# arrived. So a stage is defined by what it answers and by documents and clauses, not by phases.
#
# Closing a stage is a decision, recorded here with its date. Whether the stage's exit clauses
# hold is a measurement, made every time -- so a stage that was closed and is then contradicted
# by the repository reads as exactly that.

STAGES = [
    {
        "stage": "problem statement",
        "answers": "what problem, for whom, whether it can be solved, and whether solving it pays",
        "documents": ["Brainstorm-01", "Analysis-01", "Feasibility-01", "Costcase-01"],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "data planning",
        "answers": "what data exists, what of it is usable, what was acquired and verified, and what only a partner can supply",
        "documents": [
            "Feasibility-01",
            "Roadmap-01",
            "OKSeries-01",
            "Feasibility-02",
            "Reproducibility-01",
        ],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "requirement analysis",
        "answers": "what the solution must satisfy, which data each requirement needs, and what holds without a partner",
        "documents": ["Roadmap-01", "Audit-02", "Audit-03", "Trial-01", "Closure-01"],
        "closed": "2026-10-20, by the owner",
    },
    {
        "stage": "design",
        "answers": "the solution the first three hand over to: its requirements, architecture, contracts and decisions",
        "documents": [
            "Design-01",
            "Design-02",
            "Design-03",
            "Design-04",
            "Design-05",
            "Design-06",
            "Design-07",
            "Design-08",
            "Design-09",
        ],
        "phases": ["D1", "D2", "D3", "D4", "D5", "D6", "D7"],
        # The owner's instruction of 21 October -- document the design completely, check it for
        # flaws, then build a model and run simulations -- closed it once those two were done. On
        # 26 October the owner re-opened it for phase D2: the window into the register, the design
        # tweaked for the window and the record assistant, and a navigator designed. It reads
        # open, then done, until the owner closes it again -- closing is a decision, not a
        # measurement.
        # Closed by the owner on 30 October 2026, once phase D4 -- the extensive design check, the
        # application's inputs, launcher, motion and the chat's training -- was done. Whether its
        # exit clauses still hold is measured every time, like every closed stage's.
        # Re-opened by the owner on 3 November 2026 for phase D5, the window's visualisations, so
        # it read open, then done.
        # Closed on 6 November 2026, once phase D6 -- the dark theme -- was designed and the review
        # found nothing: whether to close it was one of the two decisions the owner left to be made
        # for them that day, so it records whose decision it was and the words that delegated it.
        # Re-opened by the owner on 10 November 2026 for phase D7, one assistant over the AI parts,
        # so it read open, then done.
        # Closed by the owner on 16 November 2026, with phase D7 designed, built and read: what was
        # left on 15 November was put to them as a list, whose third item was closing the stage,
        # and their answer was 'Do all the above'.
        "closed": "2026-11-16, by the owner",
        "closed_in_their_words": "Do all the above",
        "closed_of": "what was left on 15 November, put to the owner as a list: its third item was closing the design stage",
        "reopened_for_d7": "2026-11-10, by the owner, for phase D7",
        "reopened_for_d7_in_their_words": "Let's concentrate on the AI model, combine all the AI model into one and reconstruct it efficiently",
        "third_closed": "2026-11-06, by Claude on the owner's word",
        "third_closed_in_their_words": "i'll let you decide on the other two",
        "second_closed": "2026-10-30, by the owner",
        "second_closed_in_their_words": "complete whatever is left of the design stage and close it",
        "first_closed": "2026-10-21, by the owner",
        "reopened": "2026-10-26, by the owner, for phase D2",
        # Not closed again after D2: on 27 October the owner's instructions for the chat, a
        # friendlier window and the application added phases D3 and D4 while it was still open.
        "extended": "2026-10-27, by the owner, for phases D3 and D4",
        "reopened_again": "2026-11-03, by the owner, for phase D5",
        "reopened_again_in_their_words": "Can you design with even more attractive visualizations for the application",
        # Extended on 6 November 2026 for phase D6, the dark theme. Whether to close the stage
        # again was one of the two decisions the owner left to be made for them that day.
        "extended_again": "2026-11-06, by the owner, for phase D6",
        "extended_again_in_their_words": "A dark theme is needed, i'll let you decide on the other two",
    },
    {
        "stage": "build",
        "answers": "the product the design specifies, built, simulated and tested -- with an assistant over the project's record, and a window over both",
        "documents": ["Simulation-01", "Assistant-01"],
        "phases": [
            "E1",
            "E2",
            "E3",
            "E4",
            "E5",
            "E6",
            "E7",
            "E8",
            "E9",
            "E10",
            "E11",
            "E12",
            "E13",
            "E14",
        ],
        "closed": "",
    },
    {
        "stage": "validation with a partner",
        "answers": "whether the list holds on a commercial book, and whether chasing it changes when invoices are paid",
        "documents": ["Trial-01"],
        "phases": ["B1", "B2"],
        "closed": "",
        # Not closed -- its questions were never answered -- but retired: the owner judged a
        # partner out of reach and took the no-partner branch. A partner after this is a re-entry,
        # with the rules Closure 01 wrote for it.
        "retired": "2026-11-02, by the owner",
        "retired_in_their_words": "i don't think i can get a partner, so we should continue with the public information",
    },
    {
        # What the owner chose in the partner stage's place: the evidence that needs nobody's
        # agreement -- every public ledger held, and fourteen years of the one with the longest
        # record. It answers less than a partner would have: nothing here is a commercial book,
        # and nothing here contacts anyone.
        "stage": "validation on public evidence",
        "answers": "whether the ranking holds on every public ledger held, and how a model ages over fourteen years of one",
        "documents": ["Closure-01", "Feasibility-04", "OKSeries-02"],
        "phases": ["A11"],
        "closed": "",
        "opened": "2026-11-02, by the owner",
        "opened_in_their_words": "we should continue with the public information",
    },
    {
        "stage": "operation",
        "answers": "the cycle running on a live book",
        "documents": ["Runbook-01"],
        "closed": "",
    },
]


def _built(stem: str) -> bool:
    return any(DOCS.rglob(f"{stem}-*.docx"))


def stage_clauses() -> dict[str, dict[str, bool]]:
    """The exit clauses of each closed stage, measured from the repository."""
    road = _json(B / "plans" / "roadmap.json")
    audit2 = _json(B / "audits" / "audit2.json")
    verification = _json(PROJECT_ROOT / "evidence" / "verification.json")
    steps = clauses()
    design = _json(B / "design" / "design.json")
    return {
        "problem statement": {
            "the topic was chosen from evidenced alternatives": _built("Brainstorm-01")
            and _built("Analysis-01"),
            # Audit 02's register is keyed by claim: {"f1": {"claim": ..., "verdict": ...}, ...}
            "the feasibility verdict was re-tested as falsifiable claims, each with a verdict": len(
                audit2.get("register", {})
            )
            >= 10
            and all(c.get("verdict") for c in audit2.get("register", {}).values()),
            "gate G2 answered what the product is worth": bool(
                _json(B / "studies" / "cost.json").get("gate_g2", {}).get("verdict")
            ),
        },
        "data planning": {
            "every candidate source was assessed": bool(road.get("data_candidates"))
            and all(c.get("status") for c in road.get("data_candidates", [])),
            "the raw data the results rest on is verified by checksum": bool(
                verification.get("all_files_verified")
            )
            and bool(verification.get("series", {}).get("all_files_verified")),
            "a second real invoice-level ledger was found and tested": (
                _json(B / "studies" / "feasibility2.json")
                .get("what_changes", {})
                .get("headline", {})
                .get("new_real_ledgers", 0)
                >= 1
            ),
            "whether each file can be fetched again is measured": bool(
                _json(B / "data" / "provenance.json").get("files_checked")
            ),
        },
        "requirement analysis": {
            "every field group a partner ledger must carry says where it exists": bool(
                road.get("partner_fields")
            )
            and all(f.get("availability") for f in road.get("partner_fields", [])),
            "the input contract is fixed in code": (SRC / "data" / "ledger_schema.py").exists(),
            "every step's definition of done is measured from the repository": bool(
                road.get("steps")
            )
            and all(s["id"] in steps and s.get("done_when") for s in road.get("steps", [])),
            "the measurement the commercial claim needs is specified": bool(
                _json(B / "plans" / "trial.json").get("protocol", {}).get("estimand")
            ),
            "what holds without a partner is resolved": bool(
                _json(B / "plans" / "closure.json").get("survival")
            ),
        },
        "design": {
            "every step of the design stage is measured done": all(
                s["status"] == "done"
                for s in step_status().values()
                if s["phase"] in next(st["phases"] for st in STAGES if st["stage"] == "design")
            ),
            "the review finds nothing untraced and every flaw answered": (
                design.get("review", {}).get("untraced") == []
                and any(
                    c.get("id") == "RV-8" and c.get("verdict") == "PASS"
                    for c in design.get("review", {}).get("checks", [])
                )
            ),
        },
    }


# The phases of the stages under way after analysis closed: their unfinished steps are their own
# work, not something an earlier stage handed on. Read from the stages rather than listed: listed,
# it stopped at E3 when phase E4 was opened, and nothing noticed because E4's steps were done.
OWN_STAGE_PHASES = {
    p
    for s in STAGES
    if s["stage"] in ("design", "build", "validation on public evidence")
    for p in s.get("phases", [])
}


def carried_forward() -> list[dict]:
    """Every unfinished step outside the design stage: what the closed stages hand on unfinished."""
    return [
        {
            "step": sid,
            "phase": s["phase"],
            "status": s["status"],
            "why": s["retired"] or s["blocked"] or s["deferred"] or "open",
        }
        for sid, s in sorted(step_status().items())
        if s["status"] != "done" and s["phase"] not in OWN_STAGE_PHASES
    ]


def stage_status() -> list[dict]:
    """The lifecycle, each stage with its status: closed, open, waiting, or not started."""
    measured = stage_clauses()
    phases = phase_status()
    out = []
    for st in STAGES:
        parts = measured.get(st["stage"], {})
        ph = [phases[p] for p in st.get("phases", []) if p in phases]
        if st["closed"]:
            status = (
                "closed"
                if parts and all(parts.values())
                else "closed, but a clause no longer holds"
            )
        elif ph and all(p["status"] == "done" for p in ph):
            status = "done"
        elif st.get("retired") and ph and all(p["retired"] for p in ph if p["status"] != "done"):
            status = "retired: no partner"
        elif ph and all(p["blocked"] for p in ph if p["status"] != "done"):
            status = "waits on a partner"
        elif ph and any(p["status"] != "not done" for p in ph):
            status = "open"
        else:
            status = "not started"
        out.append(
            {
                **st,
                "status": status,
                "clauses": parts,
                "unmet": [k for k, v in parts.items() if not v],
                "documents_built": [d for d in st["documents"] if _built(d)],
            }
        )
    return out


__all__ = [
    "clauses",
    "step_status",
    "phase_status",
    "summary",
    "stage_clauses",
    "stage_status",
    "carried_forward",
    "STAGES",
    "BLOCKED",
    "DEFERRED",
    "RETIRED",
    "DEFINITION_TESTS",
    "EQUIVALENCE_TESTS",
    "PHASE_OF_STEP",
    "RECORDED_TESTS",
    "SEAL_TESTS",
]
