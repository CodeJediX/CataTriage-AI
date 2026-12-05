"""Summarise upload-labelled eyes without inferring anatomical laterality."""
from __future__ import annotations

import json


def partition_images(images: list[dict], current_analysis: dict | None) -> tuple[list[dict], list[dict]]:
    batch=(current_analysis or {}).get("observation_group")
    ordered=sorted(images,key=lambda item:item.get("id",0),reverse=True)
    if batch:
        current=[item for item in ordered if (item.get("analysis") or json.loads(item.get("analysis_json") or "{}")).get("observation_group")==batch]
    else:
        # No visit identifier exists for legacy records. Never combine different
        # eye labels from different visits into a current bilateral assessment.
        current=ordered[:1]
    identifiers={item.get("id") for item in current}
    return current,[item for item in ordered if item.get("id") not in identifiers]


def summarize_eyes(images: list[dict], current_analysis: dict | None) -> dict:
    batch = (current_analysis or {}).get("observation_group")
    images,_=partition_images(images,current_analysis)
    records = []
    for image in images:
        result = image.get("analysis") or json.loads(image.get("analysis_json") or "{}")
        if batch and result.get("observation_group") != batch:
            continue
        records.append({**image, "analysis": result})
    entries = []
    for side, label in (("Left", "Left eye"), ("Right", "Right eye"), ("Not recorded", "Eye side unknown"), ("Both", "Eye side not individually labelled")):
        group = [item for item in records if item["eye_side"] == side]
        if not group:
            continue
        valid = [item for item in group if item["analysis"].get("status") == "ok" and not item["analysis"].get("abstained")]
        withheld = [item for item in group if item["analysis"].get("status") == "ok" and item["analysis"].get("abstained")]
        positive = [item for item in valid if str(item["analysis"].get("top_class", "")).lower() == "cataract"]
        uncertain = any(item["analysis"].get("uncertainty_warning") for item in valid)
        if positive:
            status = "Cataract prediction"
            detail = f"{len(positive)} of {len(group)} uploaded images have cataract as the top model class."
            if len(positive) < len(valid):
                status = "Mixed predictions · cataract signal present"
                detail += " Results disagree across views; inspect every image."
        elif valid:
            status = "No top-class cataract prediction"
            detail = "This does not rule out cataract. Review the images and other model findings."
        elif withheld:
            status = "Model withheld interpretation"
            detail = "The research model withheld its class interpretation because its exploratory confidence or image-quality gate was triggered. This is not a negative finding."
        else:
            status = "Analysis unavailable"
            detail = "No usable prediction is available; this is not a negative finding."
        unavailable = len(group) - len(valid) - len(withheld)
        if unavailable:
            detail += f" {unavailable} image(s) could not be analysed."
        if uncertain:
            detail += " At least one result has low model confidence."
        if side not in {"Left", "Right"}:
            detail += " Left or right cannot be identified from the upload label."
        entries.append({"side": side, "label": label, "status": status, "detail": detail,
                        "cataract_signal": bool(positive), "count": len(group)})
    affected = [item["label"].lower() for item in entries if item["cataract_signal"]]
    headline = "Cataract prediction: " + " and ".join(affected) + "." if affected else "No top-class cataract prediction in the analysed views."
    if not any(item["analysis"].get("status") == "ok" and not item["analysis"].get("abstained") for item in records):
        if any(item["analysis"].get("status") == "ok" and item["analysis"].get("abstained") for item in records):
            headline = "The model withheld its class interpretation for the analysed views."
        else:
            headline = "No usable image prediction is available."
    return {"entries": entries, "headline": headline,
            "scope": "Results from this upload round only. Earlier uploads are listed separately." if batch else "Latest image only; older records have no reliable upload-round identifier."}
