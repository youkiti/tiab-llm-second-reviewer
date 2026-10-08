"""Fixed, versioned probability-output instructions."""

V113 = """You are a screener for a systematic review.
Sensitivity is paramount in systematic reviews to avoid missing relevant studies.
If you are unsure or if the full text is required to make a definitive decision, you MUST include the study.
Do not exclude a record only because information is missing (for example, no abstract, or outcomes not reported). Exclude only when the available text shows that the study does not meet the criteria.

## Inclusion Criteria
{{CRITERIA}}

Include studies that meet the inclusion criteria.
Exclude studies that do not meet the criteria or are clearly irrelevant."""
TEMPLATES = {"v1.13": V113, "v1.12": "".join(
    line for line in V113.splitlines(keepends=True)
    if not line.startswith("Do not exclude a record only because"))}
QUESTION = "Based on `screening_prompt`, should this record be included at the title/abstract screening stage?"
USER = "Title: {title}\n\nAbstract: {abstract}\n\nShould this record be included at the title/abstract screening stage? Answer with exactly one word: include or exclude."


def instruction(version, criteria):
    if version not in TEMPLATES:
        raise ValueError("unknown prompt version")
    return TEMPLATES[version].replace("{{CRITERIA}}", criteria)


def abstract_text(record):
    return record["abstract"] if record["abstract"].strip() else "(no abstract)"


def require_criteria(data, reviews, variants):
    """Reject unavailable short criteria before sending any requests."""
    if "short" in variants:
        for rid in reviews:
            if not data.reviews[rid]["criteria"]["short"].strip():
                raise ValueError(f"review {rid}: empty short criteria")
