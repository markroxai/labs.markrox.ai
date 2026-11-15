import json
import urllib.request
from typing import Any

OLLAMA_URL = "http://localhost:11434/v1/systemone"
CONFIDENCE_THRESHOLD = 0.75  # Minimum confidence required for automatic mapping


def evaluate_column_schema(
    source_system: str, column_header: str, sample_values: list[str]
) -> dict[str, Any]:
    """Calls Nimble via /v1/systemone to classify a source column."""
    payload = {
        "model": "nimble",
        "state": {
            "source_system": source_system,
            "column_header": column_header,
            "sample_values": sample_values,
        },
        "questions": {
            "target_column": {
                "type": "choice",
                "instructions": "Which canonical warehouse column does this source field map to?",
                "criteria": {
                    "user_email": "Primary email address for an individual or account",
                    "billing_phone": "Telephone or mobile contact number",
                    "shipping_postal_code": "ZIP or postal code for delivery",
                    "account_id": "Unique alphanumeric customer or user identifier",
                    "unmapped": "Does not match any known canonical field",
                },
            },
            "contains_pii": {
                "type": "noul",
                "instructions": "Does this field contain Personally Identifiable Information requiring encryption at rest?",
            },
            "mapping_reliability": {
                "type": "score",
                "instructions": "How unambiguous is this column mapping based on header and sample values?",
                "criteria": ["Ambiguous", "Likely", "Exact"],
            },
        },
    }

    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_etl_transform_rule(
    source_system: str, column_header: str, sample_values: list[str]
) -> dict[str, Any]:
    """Converts System One probabilities into an actionable ETL pipeline rule."""
    result = evaluate_column_schema(source_system, column_header, sample_values)
    answers = result["answers"]

    # 1. Extract choice & confidence
    target_col = answers["target_column"]["choice"]
    col_confidence = answers["target_column"]["confidence"]

    # 2. Extract boolean probability (noul > 0.5 means True)
    pii_prob = answers["contains_pii"]["noul"]
    is_pii = pii_prob >= 0.5

    # 3. Extract ordinal score (0 = Ambiguous, 1 = Likely, 2 = Exact)
    reliability_score = answers["mapping_reliability"]["score"]

    # 4. Decision Gate: Decide whether to auto-map or send to human/System-2 review
    if target_col == "unmapped" or col_confidence < CONFIDENCE_THRESHOLD or reliability_score < 1.0:
        status = "NEEDS_REVIEW"
        transform_action = "quarantine_for_schema_review"
    else:
        status = "AUTO_MAPPED"
        transform_action = "hash_and_encrypt" if is_pii else "direct_copy"

    return {
        "source_column": column_header,
        "target_column": target_col,
        "status": status,
        "transform_action": transform_action,
        "metrics": {
            "mapping_confidence": round(col_confidence, 4),
            "pii_probability": round(pii_prob, 4),
            "reliability_score": round(reliability_score, 3),
        },
    }


if __name__ == "__main__":
    # Sample incoming vendor columns during Extract stage
    incoming_feed = [
        {
            "source_system": "vendor_shopify_v2",
            "column_header": "cust_primary_mail",
            "sample_values": ["alex.rivera@example.com", "j.doe@company.org", "null"],
        },
        {
            "source_system": "vendor_shopify_v2",
            "column_header": "dest_zip",
            "sample_values": ["08002", "90210-1234", "10001"],
        },
        {
            "source_system": "vendor_shopify_v2",
            "column_header": "misc_ref_x9",
            "sample_values": ["A1", "B2", "Z9"],
        },
    ]

    for col in incoming_feed:
        rule = build_etl_transform_rule(
            col["source_system"], col["column_header"], col["sample_values"]
        )
        print(json.dumps(rule, indent=2))
