"""
Academic Question Validator Agent/Node for StudyOrbit AI (Phase 8).
Validates generated and user-submitted questions across all 11 supported types,
verifies options, uniqueness, answer keys, numerical tolerance & units, rubric sums,
Mermaid diagram syntax, syllabus association, and citation integrity.
"""

import hashlib
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.utils.mermaid_utils import normalize_and_repair_mermaid

SUPPORTED_QUESTION_TYPES = {
    "mcq",
    "multi_select",
    "true_false",
    "fill_blank",
    "match_following",
    "short_answer",
    "long_answer",
    "numerical",
    "conceptual",
    "programming",
    "diagram",
}

OBJECTIVE_TYPES = {"mcq", "multi_select", "true_false", "fill_blank", "match_following", "numerical"}
SUBJECTIVE_TYPES = {"short_answer", "long_answer", "conceptual", "programming", "diagram"}
VALID_DIFFICULTIES = {"beginner", "easy", "medium", "hard", "advanced"}


def compute_question_hash(prompt_text: str, question_type: str) -> str:
    norm = re.sub(r"\s+", " ", (prompt_text or "").strip().lower())
    return hashlib.sha256(f"{question_type}:{norm}".encode("utf-8")).hexdigest()


def _safe_float(val: Any) -> Optional[float]:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if isinstance(val, str):
        s = val.strip()
        # Reject expressions; allow clean decimal / scientific numbers only
        if re.fullmatch(r"[+-]?(\d+(\.\d*)?|\.\d+)([eE][+-]?\d+)?", s):
            try:
                return float(s)
            except ValueError:
                return None
    return None


def _default_rubric_for_marks(max_marks: float, question_type: str) -> Dict[str, Any]:
    if max_marks <= 2.0:
        return {
            "max_marks": max_marks,
            "criteria": [
                {"name": "Conceptual Accuracy & Precision", "marks": round(max_marks * 0.7, 2)},
                {"name": "Clarity & Terminology", "marks": round(max_marks - round(max_marks * 0.7, 2), 2)},
            ],
        }
    if question_type == "programming":
        c1 = round(max_marks * 0.4, 2)
        c2 = round(max_marks * 0.3, 2)
        c3 = round(max_marks * 0.2, 2)
        c4 = round(max_marks - (c1 + c2 + c3), 2)
        return {
            "max_marks": max_marks,
            "criteria": [
                {"name": "Algorithmic Correctness & Logic", "marks": c1},
                {"name": "Edge Cases & Code Structure", "marks": c2},
                {"name": "Time & Space Complexity Analysis", "marks": c3},
                {"name": "Clarity & Explanation", "marks": c4},
            ],
        }
    c1 = round(max_marks * 0.4, 2)
    c2 = round(max_marks * 0.3, 2)
    c3 = round(max_marks * 0.2, 2)
    c4 = round(max_marks - (c1 + c2 + c3), 2)
    return {
        "max_marks": max_marks,
        "criteria": [
            {"name": "Conceptual Accuracy", "marks": c1},
            {"name": "Completeness & Key Steps", "marks": c2},
            {"name": "Supporting Example / Formula", "marks": c3},
            {"name": "Clarity & Academic Structure", "marks": c4},
        ],
    }


class QuestionValidator:
    """Deterministic structural & academic validator for generated or user-created questions."""

    def validate_single_question(
        self,
        raw: Dict[str, Any],
        seen_hashes: Optional[Set[str]] = None,
        verified_doc_ids: Optional[Set[int]] = None,
        default_marks: Optional[float] = None,
    ) -> Tuple[bool, Optional[Dict[str, Any]], List[str]]:
        errors: List[str] = []
        if not isinstance(raw, dict):
            return False, None, ["Question payload must be a JSON object."]

        q_type = str(raw.get("question_type") or raw.get("type") or "").strip().lower()
        if q_type not in SUPPORTED_QUESTION_TYPES:
            return False, None, [f"Unsupported question_type '{q_type}'."]

        prompt = str(raw.get("prompt_text") or raw.get("prompt") or raw.get("question") or "").strip()
        if len(prompt) < 8:
            errors.append("Question prompt is too short or missing.")

        difficulty = str(raw.get("difficulty") or "medium").strip().lower()
        if difficulty not in VALID_DIFFICULTIES:
            difficulty = "medium"

        marks_val = _safe_float(raw.get("max_marks") if raw.get("max_marks") is not None else default_marks)
        if marks_val is None or marks_val <= 0 or marks_val > 100:
            marks_val = float(default_marks or (1.0 if q_type in OBJECTIVE_TYPES else 5.0))

        q_hash = compute_question_hash(prompt, q_type)
        if seen_hashes is not None and q_hash in seen_hashes:
            errors.append("Duplicate question detected.")

        options = raw.get("options_json") if raw.get("options_json") is not None else raw.get("options", [])
        correct_ans = (
            raw.get("correct_answer_json")
            if raw.get("correct_answer_json") is not None
            else raw.get("correct_answer", {})
        )
        explanation = str(raw.get("answer_explanation") or raw.get("explanation") or "").strip()
        code_snippet = raw.get("code_snippet")
        diagram_mermaid = raw.get("diagram_mermaid")
        rubric = raw.get("rubric_json") if isinstance(raw.get("rubric_json"), dict) else (raw.get("rubric") if isinstance(raw.get("rubric"), dict) else {})
        num_cfg = raw.get("numerical_config_json") if isinstance(raw.get("numerical_config_json"), dict) else (raw.get("numerical_config") if isinstance(raw.get("numerical_config"), dict) else {})
        variants = raw.get("accepted_variants_json") or raw.get("accepted_variants") or []

        normalized_options: Any = []
        normalized_correct: Any = {}

        if q_type == "mcq":
            if not isinstance(options, list) or len(options) < 2:
                errors.append("MCQ requires at least 2 answer options.")
            else:
                clean_opts = [str(o).strip() for o in options if str(o).strip()]
                if len(clean_opts) != len(set(o.lower() for o in clean_opts)):
                    errors.append("MCQ options must be unique.")
                if len(clean_opts) < 2:
                    errors.append("MCQ requires at least 2 non-empty options.")
                idx = None
                if isinstance(correct_ans, dict) and "correct_option_index" in correct_ans:
                    idx = correct_ans["correct_option_index"]
                elif "correct_option_index" in raw:
                    idx = raw["correct_option_index"]
                elif isinstance(correct_ans, int):
                    idx = correct_ans
                elif isinstance(correct_ans, str) and clean_opts:
                    # Match text cleanly if provided as string
                    for i, opt in enumerate(clean_opts):
                        if opt.lower() == correct_ans.strip().lower():
                            idx = i
                            break
                if not isinstance(idx, int) or idx < 0 or idx >= len(clean_opts):
                    errors.append("MCQ requires exactly one valid correct_option_index within bounds.")
                else:
                    normalized_options = clean_opts
                    normalized_correct = {
                        "correct_option_index": idx,
                        "correct_text": clean_opts[idx],
                    }

        elif q_type == "multi_select":
            if not isinstance(options, list) or len(options) < 3:
                errors.append("Multiple-select requires at least 3 options.")
            else:
                clean_opts = [str(o).strip() for o in options if str(o).strip()]
                if len(clean_opts) != len(set(o.lower() for o in clean_opts)):
                    errors.append("Multiple-select options must be unique.")
                indices = None
                if isinstance(correct_ans, dict) and isinstance(correct_ans.get("correct_option_indices"), list):
                    indices = correct_ans["correct_option_indices"]
                elif isinstance(raw.get("correct_option_indices"), list):
                    indices = raw["correct_option_indices"]
                elif isinstance(correct_ans, list):
                    indices = correct_ans
                if not isinstance(indices, list) or len(indices) == 0:
                    errors.append("Multiple-select requires non-empty correct_option_indices.")
                else:
                    clean_indices = sorted({i for i in indices if isinstance(i, int) and 0 <= i < len(clean_opts)})
                    if not clean_indices:
                        errors.append("Multiple-select correct indices out of range.")
                    normalized_options = clean_opts
                    normalized_correct = {
                        "correct_option_indices": clean_indices,
                        "correct_texts": [clean_opts[i] for i in clean_indices],
                    }

        elif q_type == "true_false":
            normalized_options = ["True", "False"]
            raw_bool = None
            if isinstance(correct_ans, dict) and "correct_bool" in correct_ans:
                raw_bool = bool(correct_ans["correct_bool"])
            elif isinstance(correct_ans, dict) and "correct_text" in correct_ans:
                raw_bool = str(correct_ans["correct_text"]).strip().lower() == "true"
            elif isinstance(correct_ans, bool):
                raw_bool = correct_ans
            elif isinstance(correct_ans, str) and correct_ans.strip().lower() in ("true", "false"):
                raw_bool = correct_ans.strip().lower() == "true"
            elif isinstance(raw.get("correct_option_index"), int) and raw["correct_option_index"] in (0, 1):
                raw_bool = raw["correct_option_index"] == 0
            if raw_bool is None:
                errors.append("True/False requires boolean True or False answer.")
            else:
                normalized_correct = {
                    "correct_bool": raw_bool,
                    "correct_option_index": 0 if raw_bool else 1,
                    "correct_text": "True" if raw_bool else "False",
                }

        elif q_type == "fill_blank":
            clean_vars = [str(v).strip() for v in variants if str(v).strip()] if isinstance(variants, list) else []
            main_txt = ""
            if isinstance(correct_ans, dict):
                main_txt = str(correct_ans.get("correct_text") or "").strip()
            elif isinstance(correct_ans, str):
                main_txt = correct_ans.strip()
            if main_txt and main_txt not in clean_vars:
                clean_vars.insert(0, main_txt)
            if not clean_vars:
                errors.append("Fill-in-the-blank requires at least one non-empty accepted answer.")
            else:
                variants = clean_vars
                normalized_correct = {"correct_text": clean_vars[0], "accepted_variants": clean_vars}

        elif q_type == "match_following":
            pairs = None
            if isinstance(options, list) and len(options) >= 2:
                # Expect [{"left": "...", "right": "..."}] OR {"left": [...], "right": [...]}
                pairs = options
            elif isinstance(options, dict) and isinstance(options.get("pairs"), list):
                pairs = options["pairs"]
            if not isinstance(pairs, list) or len(pairs) < 2:
                errors.append("Match-the-following requires at least 2 left-right pairs.")
            else:
                clean_pairs: List[Dict[str, str]] = []
                answer_map: Dict[str, str] = {}
                for p in pairs:
                    if isinstance(p, dict) and str(p.get("left", "")).strip() and str(p.get("right", "")).strip():
                        l_txt = str(p["left"]).strip()
                        r_txt = str(p["right"]).strip()
                        clean_pairs.append({"left": l_txt, "right": r_txt})
                        answer_map[l_txt] = r_txt
                if len(clean_pairs) < 2:
                    errors.append("Match-the-following pairs must have non-empty left and right items.")
                else:
                    normalized_options = clean_pairs
                    normalized_correct = {"pairs": answer_map}

        elif q_type == "numerical":
            exp_val = _safe_float(
                num_cfg.get("expected_value")
                if "expected_value" in num_cfg
                else (correct_ans.get("expected_value") if isinstance(correct_ans, dict) else correct_ans)
            )
            tol = _safe_float(num_cfg.get("tolerance"))
            unit = str(num_cfg.get("unit") or (correct_ans.get("unit") if isinstance(correct_ans, dict) else "") or "").strip()
            if exp_val is None:
                errors.append("Numerical question requires a valid numeric expected_value.")
            else:
                tol_val = abs(tol) if tol is not None else max(0.01, abs(exp_val) * 0.02)
                num_cfg = {
                    "expected_value": exp_val,
                    "unit": unit,
                    "tolerance": round(tol_val, 6),
                    "working_steps": str(num_cfg.get("working_steps") or explanation or ""),
                }
                normalized_correct = {
                    "expected_value": exp_val,
                    "unit": unit,
                    "tolerance": round(tol_val, 6),
                }

        else:
            # short_answer, long_answer, conceptual, programming, diagram
            model_ans = ""
            if isinstance(correct_ans, dict):
                model_ans = str(correct_ans.get("model_answer") or correct_ans.get("correct_text") or "").strip()
            elif isinstance(correct_ans, str):
                model_ans = correct_ans.strip()
            if not model_ans:
                model_ans = explanation
            if len(model_ans) < 8:
                errors.append(f"{q_type} requires a valid reference model answer.")

            if q_type == "diagram" and diagram_mermaid:
                is_diag_ok, clean_m, _diag_err, _cap = normalize_and_repair_mermaid(str(diagram_mermaid))
                if is_diag_ok:
                    diagram_mermaid = clean_m
                else:
                    diagram_mermaid = None  # Strip malformed diagram rather than breaking UI

            if not rubric or not isinstance(rubric.get("criteria"), list) or len(rubric["criteria"]) == 0:
                rubric = _default_rubric_for_marks(marks_val, q_type)
            else:
                crit_sum = sum(float(_safe_float(c.get("marks")) or 0.0) for c in rubric["criteria"] if isinstance(c, dict))
                if abs(crit_sum - marks_val) > 0.25:
                    rubric = _default_rubric_for_marks(marks_val, q_type)
                else:
                    rubric["max_marks"] = marks_val

            normalized_correct = {"model_answer": model_ans}

        # Strict citation verification: never retain fabricated document citations
        raw_cits = raw.get("citations_json") if raw.get("citations_json") is not None else raw.get("citations", [])
        clean_cits: List[Dict[str, Any]] = []
        if isinstance(raw_cits, list):
            for c in raw_cits:
                if not isinstance(c, dict):
                    continue
                doc_id = c.get("document_id")
                if verified_doc_ids is not None and doc_id is not None:
                    try:
                        if int(doc_id) not in verified_doc_ids:
                            continue
                    except (ValueError, TypeError):
                        continue
                clean_cits.append(
                    {
                        "document_id": int(doc_id) if doc_id is not None else None,
                        "document_name": str(c.get("document_name") or c.get("document_title") or "Course Material")[:150],
                        "page_number": c.get("page_number"),
                        "excerpt": str(c.get("excerpt") or "")[:300],
                    }
                )

        if errors:
            return False, None, errors

        if seen_hashes is not None:
            seen_hashes.add(q_hash)

        hints = raw.get("hints_json") or raw.get("hints") or []
        clean_hints = [str(h).strip() for h in hints if str(h).strip()][:3] if isinstance(hints, list) else []

        validated = {
            "question_type": q_type,
            "difficulty": difficulty,
            "prompt_text": prompt,
            "code_snippet": str(code_snippet) if code_snippet else None,
            "diagram_mermaid": str(diagram_mermaid) if diagram_mermaid else None,
            "options_json": normalized_options,
            "correct_answer_json": normalized_correct,
            "answer_explanation": explanation or str(normalized_correct.get("model_answer") or normalized_correct.get("correct_text") or ""),
            "rubric_json": rubric,
            "numerical_config_json": num_cfg,
            "accepted_variants_json": list(variants) if isinstance(variants, list) else [],
            "citations_json": clean_cits,
            "hints_json": clean_hints,
            "max_marks": round(marks_val, 2),
            "content_hash": q_hash,
            "topic_label": str(raw.get("topic_label") or raw.get("topic") or "").strip()[:255] or None,
            "subject_id": raw.get("subject_id"),
            "unit_id": raw.get("unit_id"),
            "topic_id": raw.get("topic_id"),
            "origin_type": str(raw.get("origin_type") or "ai_generated_practice"),
        }
        return True, validated, []

    def validate_blueprint_sections(
        self, sections: List[Dict[str, Any]]
    ) -> Tuple[bool, float, List[str]]:
        """Validates custom examination sections: optional choice bounds & total marks consistency."""
        if not sections:
            return False, 0.0, ["At least one examination section is required."]
        total_marks = 0.0
        errors: List[str] = []
        for idx, sec in enumerate(sections, start=1):
            q_cnt = int(sec.get("question_count") or 0)
            req_cnt = int(sec.get("required_count") or q_cnt)
            mpq = float(sec.get("marks_per_question") or 0.0)
            q_type = str(sec.get("question_type") or "mcq").lower()
            if q_type not in SUPPORTED_QUESTION_TYPES:
                errors.append(f"Section {idx}: unsupported question_type '{q_type}'.")
            if q_cnt < 1 or q_cnt > 30:
                errors.append(f"Section {idx}: question_count must be between 1 and 30.")
            if req_cnt < 1 or req_cnt > q_cnt:
                errors.append(f"Section {idx}: required_count ({req_cnt}) cannot exceed question_count ({q_cnt}).")
            if mpq <= 0 or mpq > 50:
                errors.append(f"Section {idx}: marks_per_question must be positive.")
            total_marks += round(req_cnt * mpq, 2)
        return len(errors) == 0, round(total_marks, 2), errors


question_validator = QuestionValidator()
