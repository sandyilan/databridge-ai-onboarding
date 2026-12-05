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
ALIAS_HEADERS = [
    ["Load ID", "Shipment ID", "Tracking Number"],
    ["Origin", "From", "Source"],
    ["Destination", "To"],
    ["Ship Date", "Shipment Date", "Pickup Date"],
    ["Delivered At", "Delivery Date", "Delivered Date"],
    ["Status", "Shipment Status", "Delivery Status"],
]

# These 12 sets intentionally use terms that are not in app.api.ALIASES.
# They are held out from the alias rules and show generalization separately.
HELD_OUT_HEADER_SETS = [
    ["Waybill Ref", "Pickup Hub", "Receiving Hub", "Dispatch Day", "Arrival Day", "Parcel Stage"],
    ["Consignment Ref", "Collection Point", "Drop Point", "Dispatch Date", "Arrival Date", "Current State"],
    ["Parcel Code", "Origin Depot", "Destination Depot", "Collection Date", "Completion Date", "Journey Status"],
    ["Order Reference", "Send From", "Send To", "Handover Date", "Completed Date", "Fulfilment State"],
    ["Package Identifier", "Source Depot", "Target Depot", "Outbound Date", "Receipt Date", "Delivery Outcome"],
    ["Reference Number", "Collection Hub", "Delivery Hub", "Collection Day", "Received Day", "Tracking State"],
    ["Waybill", "Start Location", "End Location", "Booked Date", "Finished Date", "Package Status"],
    ["Consignment Number", "Departure Location", "Arrival Location", "Dispatch Timestamp", "Delivered Timestamp", "Transit Status"],
    ["Parcel Reference", "Origin Site", "Destination Site", "Collection Date", "Arrival Date", "Fulfillment Status"],
    ["Shipment Reference", "Pickup Hub", "Drop-off Hub", "Handover Date", "Received Date", "Parcel Status"],
    ["Manifest ID", "Dispatch Location", "Receipt Location", "Send Date", "Received On", "Delivery State"],
    ["Transport ID", "From Depot", "To Depot", "Outward Date", "Arrival On", "Current Status"],
]


def expected_mapping(headers):
    return dict(zip(FIELDS, headers, strict=True))


def build_variants():
    variants = []
    for index in range(28):
        headers = []
        divisor = 1
        for options in ALIAS_HEADERS:
            headers.append(options[(index // divisor) % len(options)])
            divisor *= len(options)
        variants.append(
            {
                "name": f"alias_{index + 1:02d}",
                "headers": headers,
                "expected": expected_mapping(headers),
                "group": "alias_based",
            }
        )
    for index, headers in enumerate(HELD_OUT_HEADER_SETS, start=1):
        variants.append(
            {
                "name": f"held_out_{index:02d}",
                "headers": headers,
                "expected": expected_mapping(headers),
                "group": "held_out",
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
    scores_by_group = {"alias_based": [], "held_out": []}
    failures = []
    for variant in variants:
        try:
            prediction = suggest_mapping(variant["headers"]) if provider == "rules" else ollama_mapping(variant["headers"])
            score = exact_field_accuracy(prediction, variant["expected"])
            scores.append(score)
            scores_by_group[variant["group"]].append(score)
        except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError) as error:
            failures.append({"variant": variant["name"], "error": type(error).__name__})

    return {
        "variants_attempted": len(variants),
        "variants_scored": len(scores),
        "field_accuracy": round(sum(scores) / len(scores), 4) if scores else None,
        "alias_based_field_accuracy": round(sum(scores_by_group["alias_based"]) / len(scores_by_group["alias_based"]), 4) if scores_by_group["alias_based"] else None,
        "held_out_field_accuracy": round(sum(scores_by_group["held_out"]) / len(scores_by_group["held_out"]), 4) if scores_by_group["held_out"] else None,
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
