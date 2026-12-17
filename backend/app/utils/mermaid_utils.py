"""
Shared Mermaid Diagram Extraction, Normalization, Security Validation & Deterministic Repair Utility.

Used globally across Learning Studio notes/diagrams, AI Tutor, Exam Survival kits,
Assessment question validation, and Academic PDF exports.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

MERMAID_HEADERS = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "classDiagram",
    "stateDiagram-v2",
    "stateDiagram",
    "erDiagram",
    "mindmap",
    "timeline",
    "gantt",
    "pie",
)

DANGEROUS_MERMAID_TOKENS = (
    "<script",
    "javascript:",
    "onerror=",
    "onload=",
    "<iframe",
    "onclick=",
    "onmouseover=",
    "<object",
    "<embed",
    "data:text/html",
    "@import",
)

_HEADER_PREFIX_RE = re.compile(
    r"^(flowchart\s+(?:TD|TB|BT|RL|LR)|flowchart|graph\s+(?:TD|TB|BT|RL|LR)|graph|"
    r"sequenceDiagram|classDiagram|stateDiagram-v2|stateDiagram|erDiagram|mindmap|timeline|gantt|pie)\b(.*)$",
    re.IGNORECASE,
)

_CAPTION_LINE_RE = re.compile(
    r"^\s*(?:[*_]{1,2}\s*)?(?:Figure|Fig\.?|Caption|Diagram\s+Caption)\s*\d*\s*[:\-]\s*(.+)$",
    re.IGNORECASE,
)

_MARKDOWN_HEADING_OR_BULLET_RE = re.compile(
    r"^\s*(?:#{1,6}\s+\S|[-*+]\s+[A-Za-z0-9*_`(]|\d+[.)]\s+[A-Za-z0-9*_`(])"
)

_MERMAID_EDGE_OR_DIRECTIVE_RE = re.compile(
    r"(-->|---|-\.-|-\.->|==>|-->>|->>|<-->|<--|x--x|o--o|\|\||\}o|o\{|^\s*subgraph\b|^\s*end\s*$|"
    r"^\s*participant\b|^\s*actor\b|^\s*classDef\b|^\s*class\s+[A-Za-z0-9_]+|^\s*style\s+[A-Za-z0-9_]+|^\s*linkStyle\b|"
    r"^\s*direction\s+(?:TB|TD|BT|RL|LR)|^\s*note\s+(?:left|right|over)\b|^\s*loop\b|^\s*alt\b|^\s*else\b|^\s*opt\b|"
    r"^\s*state\s+(?!is\b|was\b|are\b|gets\b|updates\b)[A-Za-z0-9_\"<\[]|^\s*%%|^\s*section\b|^\s*title\s+|"
    r"^\s*[A-Za-z_][A-Za-z0-9_]*\s*(?:\[|\(|\{|\:\s)|^\s*\"[^\"]+\"\s*:)",
    re.IGNORECASE,
)


def has_dangerous_mermaid_tokens(text: str) -> Optional[str]:
    low = (text or "").lower()
    for tok in DANGEROUS_MERMAID_TOKENS:
        if tok in low:
            return f"Disallowed security token '{tok}' detected in diagram."
    return None


def _normalize_header_line(line: str) -> Optional[str]:
    m = _HEADER_PREFIX_RE.match(line.strip())
    if not m:
        return None
    head = m.group(1).strip()
    rest = m.group(2).strip()
    parts = head.split()
    canon_kw = {
        "flowchart": "flowchart",
        "graph": "graph",
        "sequencediagram": "sequenceDiagram",
        "classdiagram": "classDiagram",
        "statediagram-v2": "stateDiagram-v2",
        "statediagram": "stateDiagram",
        "erdiagram": "erDiagram",
        "mindmap": "mindmap",
        "timeline": "timeline",
        "gantt": "gantt",
        "pie": "pie",
    }.get(parts[0].lower(), parts[0])
    if len(parts) > 1 and canon_kw in ("flowchart", "graph"):
        return f"{canon_kw} {parts[1].upper()}" + (f" {rest}" if rest else "")
    return canon_kw + (f" {rest}" if rest else "")


def _sanitize_mermaid_text_chars(text: str) -> str:
    """Converts smart typographic quotes to ASCII equivalents cleanly."""
    return (
        (text or "")
        .replace("\r\n", "\n")
        .replace("\u201c", '"')
        .replace("\u201d", '"')
        .replace("\u2018", "'")
        .replace("\u2019", "'")
    )


def _quote_balanced_round_node_labels(line: str) -> str:
    """Quotes round-node labels NodeId(Label) containing punctuation or nested parentheses."""
    out: List[str] = []
    i = 0
    in_quotes = False
    in_pipe_label = False
    n = len(line)

    while i < n:
        ch = line[i]
        if ch == '"':
            in_quotes = not in_quotes
            out.append(ch)
            i += 1
            continue
        if not in_quotes and ch == '|':
            in_pipe_label = not in_pipe_label
            out.append(ch)
            i += 1
            continue
        if not in_quotes and not in_pipe_label and ch.isalpha():
            prev_ch = line[i - 1] if i > 0 else ""
            if not (prev_ch.isalnum() or prev_ch in "_([."):
                id_match = re.match(r"[A-Za-z][A-Za-z0-9_]*", line[i:])
                if id_match:
                    node_id = id_match.group(0)
                    open_idx = i + len(node_id)
                    if open_idx < n and line[open_idx] == "(":
                        next_after = line[open_idx + 1] if open_idx + 1 < n else ""
                        if next_after not in ("(", "[", '"'):
                            depth = 1
                            j = open_idx + 1
                            while j < n and depth > 0:
                                if line[j] == "(":
                                    depth += 1
                                elif line[j] == ")":
                                    depth -= 1
                                j += 1
                            if depth == 0:
                                close_idx = j - 1
                                after_close = line[j] if j < n else ""
                                if after_close not in (")", "]"):
                                    cleaned = line[open_idx + 1 : close_idx].strip().replace("`", "")
                                    if cleaned and re.search(r"[+\-*/:(),=<>'`\\_$?&#]", cleaned):
                                        safe_label = cleaned.replace('"', "'")
                                        out.append(f'{node_id}("{safe_label}")')
                                        i = j
                                        continue
        out.append(ch)
        i += 1

    return "".join(out)


def _quote_special_node_labels(line: str, *, is_flow_or_graph: bool = True, aggressive_parens: bool = False) -> str:
    """
    Safely quotes unquoted flowchart/graph square-bracket node labels, diamond `{...}` labels,
    subgraph titles, and pipe edge labels `-->|...|` containing punctuation/math (e.g. `H_prev[Hidden State h_t-1]`)
    while renaming reserved lowercase `end` node IDs safely and leaving Mermaid comments untouched.
    """
    stripped = line.lstrip()
    if stripped.startswith(("%%", "style ", "classDef ", "linkStyle ")):
        return line
    if not is_flow_or_graph:
        return line

    sub_match = re.match(r"^(\s*)subgraph\s+(.+)$", line, re.IGNORECASE)
    if sub_match:
        indent, sub_rest = sub_match.group(1), sub_match.group(2).strip()
        if (
            not sub_rest.startswith('"')
            and not re.match(r"^[A-Za-z][A-Za-z0-9_]*\s*\[.*\]$", sub_rest)
            and (re.search(r"\s", sub_rest) or re.search(r"[+\-*/:(),=<>'`\\_$?&#]", sub_rest))
        ):
            safe_sub = sub_rest.replace('"', "'")
            return f'{indent}subgraph "{safe_sub}"'

    updated = line
    if stripped.lower() != "end":
        updated = re.sub(r"\bend(?=\s*(?:\[|\(|\{|-->|---|\.-|==>))", "EndNode", updated)
        updated = re.sub(r"((?:-->|---|-\.->|==>)\s*(?:\|[^|\n]*\|\s*)?)end\b", r"\1EndNode", updated)

    def _repl_square(match: re.Match[str]) -> str:
        node_id = match.group(1)
        label = match.group(2).strip().replace("`", "")
        if not label or (label.startswith('"') and label.endswith('"')) or label.startswith(("[", "(", "{", "/")):
            return match.group(0)
        if re.search(r"[+\-*/:(),=<>\"'`\\$?&#]", label) or "_" in label:
            escaped = label.replace('"', "'")
            return f'{node_id}["{escaped}"]'
        return f"{node_id}[{label}]" if label != match.group(2).strip() else match.group(0)

    updated = re.sub(r"\b([A-Za-z][A-Za-z0-9_]*)\[([^\[\]\n]+)\]", _repl_square, updated)

    def _repl_brace(match: re.Match[str]) -> str:
        node_id = match.group(1)
        label = match.group(2).strip().replace("`", "")
        if not label or (label.startswith('"') and label.endswith('"')) or label.startswith("{"):
            return match.group(0)
        if re.search(r"[+\-*/:(),=<>\"'`\\$?&#]", label) or "_" in label:
            escaped = label.replace('"', "'")
            return f'{node_id}{{"{escaped}"}}'
        return match.group(0)

    updated = re.sub(r"\b([A-Za-z][A-Za-z0-9_]*)\{([^{}\n]+)\}", _repl_brace, updated)

    def _repl_edge(match: re.Match[str]) -> str:
        arrow = match.group(1)
        label = match.group(2).strip().replace("`", "")
        if not label or (label.startswith('"') and label.endswith('"')):
            return match.group(0)
        if re.search(r"[+\-*/:(),=<>'`\\$?&#_]", label):
            escaped = label.replace('"', "'")
            return f'{arrow}|"{escaped}"|'
        return match.group(0)

    updated = re.sub(r"(-->|---|-\.->|==>)\|([^|\n]+)\|", _repl_edge, updated)
    if aggressive_parens or "(" in updated:
        updated = _quote_balanced_round_node_labels(updated)
    return updated


def extract_and_normalize_mermaid(raw: str) -> Dict[str, Any]:
    """
    Extracts clean Mermaid source from fenced or raw diagram strings while separating
    accidentally embedded Markdown headings, *Figure: ...* captions, bullet points, or trailing prose.
    """
    text = _sanitize_mermaid_text_chars(raw).strip()
    if not text:
        return {
            "mermaid_syntax": "",
            "extracted_caption": None,
            "extracted_trailing_prose": "",
            "header_detected": None,
            "security_error": None,
        }

    sec_err = has_dangerous_mermaid_tokens(text)
    if sec_err:
        return {
            "mermaid_syntax": "",
            "extracted_caption": None,
            "extracted_trailing_prose": "",
            "header_detected": None,
            "security_error": sec_err,
        }

    # Unwrap accidental triple backtick fences inside content
    lines = text.splitlines()
    unwrapped: List[str] = []
    for idx, ln in enumerate(lines):
        st = ln.strip()
        if st.startswith("```"):
            continue
        unwrapped.append(ln)

    # Locate first valid Mermaid header line (skipping leading %% comments if any precede it)
    header_idx: Optional[int] = None
    leading_comments: List[str] = []
    for idx, ln in enumerate(unwrapped):
        st = ln.strip()
        if not st:
            continue
        if st.startswith("%%"):
            leading_comments.append(ln)
            continue
        if _normalize_header_line(st) is not None:
            header_idx = idx
            break

    if header_idx is None:
        return {
            "mermaid_syntax": "\n".join(unwrapped).strip(),
            "extracted_caption": None,
            "extracted_trailing_prose": "",
            "header_detected": None,
            "security_error": None,
        }

    normalized_hdr = _normalize_header_line(unwrapped[header_idx]) or unwrapped[header_idx]
    is_flow_or_graph = bool(re.match(r"^(?:flowchart|graph)\b", normalized_hdr, re.IGNORECASE))
    is_free_hierarchy = bool(re.match(r"^(?:mindmap|timeline|gantt|pie)\b", normalized_hdr, re.IGNORECASE))
    body_lines = leading_comments + [normalized_hdr]
    caption_lines: List[str] = []
    trailing_prose: List[str] = []
    in_caption = False

    for ln in unwrapped[header_idx + 1 :]:
        st = ln.strip()
        if not st:
            if in_caption:
                in_caption = False
            else:
                body_lines.append("")
            continue

        # Preserve valid Mermaid comments
        if st.startswith("%%"):
            in_caption = False
            body_lines.append(ln)
            continue

        # Detect *Figure: ...* or Figure 1: ... accidentally included inside Mermaid block
        cap_m = _CAPTION_LINE_RE.match(ln)
        if cap_m:
            in_caption = True
            cap_text = cap_m.group(0).strip()
            cap_text = cap_text.strip("*_ ").strip()
            caption_lines.append(cap_text)
            continue

        # Continuation lines of an italic/plain caption or trailing prose before any arrow/syntax
        if in_caption and not _MERMAID_EDGE_OR_DIRECTIVE_RE.search(st):
            caption_lines.append(st.strip("*_ ").strip())
            continue

        in_caption = False

        # Detect Markdown headings / prose bullets accidentally put inside diagram block
        if not is_free_hierarchy and _MARKDOWN_HEADING_OR_BULLET_RE.match(ln) and not _MERMAID_EDGE_OR_DIRECTIVE_RE.search(st):
            trailing_prose.append(ln)
            continue

        # Detect plain English prose paragraphs with multiple words and no Mermaid syntax markers
        words = st.split()
        if (
            not is_free_hierarchy
            and len(words) >= 5
            and not _MERMAID_EDGE_OR_DIRECTIVE_RE.search(st)
            and not re.search(r"[\[\]\{\}\(\)]|-->|---|==>", st)
        ):
            trailing_prose.append(ln)
            continue

        body_lines.append(_quote_special_node_labels(ln, is_flow_or_graph=is_flow_or_graph))

    # Trim trailing blank lines cleanly
    while body_lines and not body_lines[-1].strip():
        body_lines.pop()

    # Repair unclosed subgraph blocks if exact subgraph count > end count
    subgraph_count = sum(1 for ln in body_lines if re.match(r"^\s*subgraph\b", ln, re.IGNORECASE))
    end_count = sum(1 for ln in body_lines if re.match(r"^\s*end\s*$", ln, re.IGNORECASE))
    while subgraph_count > end_count:
        body_lines.append("    end")
        end_count += 1

    clean_caption = " ".join(c for c in caption_lines if c).strip() or None
    if clean_caption and not clean_caption.lower().startswith("figure"):
        clean_caption = f"Figure: {clean_caption}"

    clean_syntax = "\n".join(body_lines).strip()
    header_detected = _normalize_header_line(
        next((ln for ln in body_lines if ln.strip() and not ln.strip().startswith("%%")), "")
    )
    return {
        "mermaid_syntax": clean_syntax,
        "extracted_caption": clean_caption,
        "extracted_trailing_prose": "\n".join(trailing_prose).strip(),
        "header_detected": header_detected,
        "security_error": None,
    }


def validate_mermaid_syntax_strict(syntax: str) -> Tuple[bool, Optional[str]]:
    """
    Validates normalized Mermaid syntax for header, security, node/edge presence,
    and balanced brackets/braces/parentheses.
    """
    cleaned = (syntax or "").strip()
    if not cleaned:
        return False, "Empty Mermaid syntax."

    sec_err = has_dangerous_mermaid_tokens(cleaned)
    if sec_err:
        return False, sec_err

    first_line = next(
        (ln.strip() for ln in cleaned.splitlines() if ln.strip() and not ln.strip().startswith("%%")),
        "",
    )
    if not any(first_line.startswith(h) for h in MERMAID_HEADERS):
        return False, f"Unrecognized Mermaid diagram header: '{first_line[:40]}'."

    content_lines = [ln for ln in cleaned.splitlines() if ln.strip() and not ln.strip().startswith("%%")]
    if len(content_lines) < 2:
        return False, "Diagram contains only a header with no nodes or edges."

    is_sequence_or_class = any(first_line.startswith(h) for h in ("sequenceDiagram", "classDiagram"))
    pairs = {"(": ")", "[": "]", "{": "}"}
    stack: List[str] = []
    in_quotes = False
    for ln in content_lines:
        # Ignore sequence/class message text after ':' when checking bracket balance
        scan_ln = ln.split(":", 1)[0] if is_sequence_or_class and ":" in ln else ln
        for ch in scan_ln:
            if ch == '"':
                in_quotes = not in_quotes
                continue
            if in_quotes:
                continue
            if ch in pairs:
                stack.append(pairs[ch])
            elif ch in (")", "]", "}"):
                if not stack or stack.pop() != ch:
                    return False, f"Unbalanced delimiter '{ch}' in Mermaid diagram."
    if in_quotes:
        return False, "Unclosed quotation mark in Mermaid diagram."
    if stack:
        return False, "Unclosed bracket or parenthesis in Mermaid diagram."

    return True, None


def normalize_and_repair_mermaid(raw: str) -> Tuple[bool, str, Optional[str], Optional[str]]:
    """
    Extracts, normalizes, and performs bounded deterministic repair (up to 2 passes).
    Returns (is_valid, clean_syntax, validation_error, extracted_caption).
    """
    extracted = extract_and_normalize_mermaid(raw)
    if extracted["security_error"]:
        return False, "", extracted["security_error"], None

    candidate = extracted["mermaid_syntax"]
    caption = extracted["extracted_caption"]
    ok, err = validate_mermaid_syntax_strict(candidate)
    if ok:
        return True, candidate, None, caption

    # Pass 2 deterministic repair: strip stray lines causing quote/bracket imbalance
    repaired_lines: List[str] = []
    is_flow_or_graph = bool(re.match(r"^(?:flowchart|graph)\b", candidate.lstrip(), re.IGNORECASE))
    for ln in candidate.splitlines():
        st = ln.strip()
        if st.count('"') % 2 == 1:
            ln = ln + '"'
        repaired_lines.append(
            _quote_special_node_labels(ln, is_flow_or_graph=is_flow_or_graph, aggressive_parens=True)
        )
    candidate2 = "\n".join(repaired_lines).strip()
    ok2, err2 = validate_mermaid_syntax_strict(candidate2)
    return ok2, candidate2, (None if ok2 else err2), caption


def sanitize_markdown_mermaid_blocks(markdown_text: str) -> str:
    """
    Normalizes fenced ```mermaid blocks in Markdown notes/messages so diagrams contain ONLY
    valid Mermaid syntax, and any accidentally embedded *Figure:...* captions or trailing prose
    are moved cleanly outside right below the fenced code block.
    Handles unclosed trailing ```mermaid blocks safely without corrupting valid Markdown.
    """
    if not markdown_text or "```" not in markdown_text:
        return markdown_text

    lines = markdown_text.replace("\r\n", "\n").splitlines()
    out: List[str] = []
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        stripped = raw_line.strip()
        if re.match(r"^```\s*mermaid\b", stripped, re.IGNORECASE):
            block_lines: List[str] = []
            i += 1
            while i < len(lines):
                cur = lines[i]
                cur_s = cur.strip()
                if cur_s == "```":
                    i += 1
                    break
                # Stop before a new top-level Markdown heading if AI forgot closing ```
                if re.match(r"^#{1,3}\s+\S", cur_s):
                    break
                block_lines.append(cur)
                i += 1

            extracted = extract_and_normalize_mermaid("\n".join(block_lines))
            if extracted["security_error"]:
                out.append(f"> Diagram omitted due to security policy: {extracted['security_error']}")
            else:
                out.append("```mermaid")
                out.append(extracted["mermaid_syntax"] or "\n".join(block_lines).strip())
                out.append("```")
                if extracted["extracted_caption"]:
                    out.append("")
                    out.append(f"*{extracted['extracted_caption']}*")
                if extracted["extracted_trailing_prose"]:
                    out.append("")
                    out.append(extracted["extracted_trailing_prose"])
            continue

        out.append(raw_line)
        i += 1

    return "\n".join(out)
