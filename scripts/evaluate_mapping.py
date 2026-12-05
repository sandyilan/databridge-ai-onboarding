"""Evaluate alias rules and local Ollama mapping on synthetic header variants."""

import argparse
import json
import os
import sys
from datetime import date
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from app.api import AIAssistedMapping, suggest_mapping


FIELDS = ["shipment_id", "origin", "destination", "ship_date", "delivered_at", "status"]
HEADER_SETS = [
    ["Load ID", "Origin", "Destination", "Ship Date", "Delivered At", "Status"],
    ["Tracking Number", "From", "To", "Shipment Date", "Delivery Date", "Delivery Status"],
    ["Shipment ID", "Source", "Destination", "Pickup Date", "Delivered Date", "Shipment Status"],
    ["loadid", "origin", "destination", "shipdate", "deliveredat", "shipmentstatus"],
    ["Tracking Number", "Pickup Location", "Delivery Location", "Ship Date", "Delivered At", "Status"],
]


def expected_mapping(headers):
    return dict(zip(FIELDS, headers, strict=True))


def build_variants():
    variants = []
    for index in range(40):
        headers = HEADER_SETS[index % len(HEADER_SETS)].copy()
        variants.append(
            {
                "name": f"variant_{index + 1:02d}",
                "headers": headers,
                "expected": expected_mapping(headers),
            }
        )
    return variants


def exact_field_accuracy(predictions, expected):
    matches = sum(predictions.get(field) == expected[field] for field in FIELDS)
    return matches / len(FIELDS)


def ollama_mapping(columns):
    response = requests.post(
        f'{os.getenv("OLLAMA_URL", "http://localhost:11434").rstrip("/")}/api/chat',
        json={
            "model": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
            "messages": [
                {"role": "system", "content": "Map shipment headers to standard fields. Use supplied headers only and do not reuse a column."},
                {"role": "user", "content": json.dumps({"headers": columns, "fields": FIELDS})},
            ],
            "format": AIAssistedMapping.model_json_schema(),
            "stream": False,
            "options": {"temperature": 0},
        },
        timeout=90,
    )
    response.raise_for_status()
    parsed = AIAssistedMapping.model_validate(json.loads(response.json()["message"]["content"]))
    return {
        field: value["column"] if isinstance(value, dict) else value.column
        for field, value in parsed.model_dump().items()
    }


def score_provider(variants, provider):
    scores = []
    failures = []
    for variant in variants:
        try:
            prediction = suggest_mapping(variant["headers"]) if provider == "rules" else ollama_mapping(variant["headers"])
            scores.append(exact_field_accuracy(prediction, variant["expected"]))
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as error:
            failures.append({"variant": variant["name"], "error": type(error).__name__})

    return {
        "variants_attempted": len(variants),
        "variants_scored": len(scores),
        "field_accuracy": round(sum(scores) / len(scores), 4) if scores else None,
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["rules", "ollama", "both"], default="both")
    parser.add_argument("--output", default="docs/evaluation_results.json")
    arguments = parser.parse_args()

    variants = build_variants()
    results = {"evaluated_at": date.today().isoformat(), "variant_count": len(variants)}
    if arguments.provider in {"rules", "both"}:
        results["rules"] = score_provider(variants, "rules")
    if arguments.provider in {"ollama", "both"}:
        results["ollama"] = score_provider(variants, "ollama")

    output_path = Path(arguments.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
