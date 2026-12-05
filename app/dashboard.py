import csv
import hashlib
import io
import os
import re

from openpyxl import load_workbook
import requests
import streamlit as st


API_BASE_URL = os.getenv("DATABRIDGE_API_URL", "http://127.0.0.1:8000")
API_URL = f"{API_BASE_URL}/datasets/upload"
SUGGEST_URL = f"{API_BASE_URL}/datasets/suggest-mapping"
SKIP_OPTION = "-- Skip this field --"

ALIASES = {
    "shipment_id": ["loadid", "shipmentid", "trackingnumber"],
    "origin": ["origin", "from", "source"],
    "destination": ["destination", "to"],
    "ship_date": ["shipdate", "shipmentdate", "pickupdate"],
    "delivered_at": ["deliveredat", "deliverydate", "delivereddate"],
    "status": ["status", "shipmentstatus", "deliverystatus"],
}

FIELD_LABELS = {
    "shipment_id": "Shipment ID (required)",
    "origin": "Origin",
    "destination": "Destination",
    "ship_date": "Ship date (required)",
    "delivered_at": "Delivery date",
    "status": "Status",
}


def normalize_header(header):
    return re.sub(r"[^a-z0-9]", "", header.lower())


def suggest_mapping(columns):
    headers_by_name = {
        normalize_header(column): column
        for column in columns
    }

    mapping = {}

    for standard_name, aliases in ALIASES.items():
        mapping[standard_name] = next(
            (
                headers_by_name[alias]
                for alias in aliases
                if alias in headers_by_name
            ),
            None,
        )

    return mapping


def read_headers(file_bytes, filename):
    if filename.lower().endswith(".xlsx"):
        workbook = load_workbook(io.BytesIO(file_bytes), read_only=True, data_only=True)
        try:
            headers = next(workbook.active.iter_rows(values_only=True), None)
        finally:
            workbook.close()
        headers = [str(value).strip() if value is not None else "" for value in headers] if headers else None
    else:
        text = file_bytes.decode("utf-8-sig")
        reader = csv.reader(io.StringIO(text))
        headers = next(reader, None)

    if not headers:
        raise ValueError("The CSV needs a header row.")

    headers = [header.strip() for header in headers]

    if any(not header for header in headers):
        raise ValueError("The CSV has a blank column name.")

    if len(set(headers)) != len(headers):
        raise ValueError("The CSV has repeated column names.")

    return headers


st.set_page_config(page_title="DataBridge", page_icon="🚚", layout="wide")

st.title("DataBridge")
st.write("Review the suggested column mapping before loading shipment data.")

uploaded_file = st.file_uploader(
    "Choose a shipment CSV or Excel file",
    type=["csv", "xlsx"],
)

if uploaded_file is not None:
    file_bytes = uploaded_file.getvalue()

    try:
        headers = read_headers(file_bytes, uploaded_file.name)
    except (UnicodeDecodeError, csv.Error, ValueError, OSError) as error:
        st.error(str(error))
    else:
        upload_key = hashlib.sha256(file_bytes).hexdigest()[:16]
        mapping_state_key = f"mapping_suggestions_{upload_key}"
        explanation_state_key = f"mapping_explanations_{upload_key}"
        source_state_key = f"mapping_source_{upload_key}"
        if mapping_state_key not in st.session_state:
            st.session_state[mapping_state_key] = suggest_mapping(headers)
            st.session_state[explanation_state_key] = {}
            st.session_state[source_state_key] = "rules"

        selectbox_keys = {
            field: f"mapping_{upload_key}_{field}"
            for field in FIELD_LABELS
        }

        st.caption("Only the column names are sent for AI suggestions. Spreadsheet rows are not sent.")
        if st.button("Ask AI for mapping suggestions", key=f"ask_ai_{upload_key}"):
            try:
                ai_response = requests.post(
                    SUGGEST_URL,
                    json={"columns": headers},
                    timeout=45,
                )
                if ai_response.status_code >= 400:
                    st.error(f"Could not suggest a mapping: {ai_response.text}")
                else:
                    suggestion_result = ai_response.json()
                    st.session_state[mapping_state_key] = suggestion_result["mapping"]
                    st.session_state[explanation_state_key] = suggestion_result.get("explanations", {})
                    st.session_state[source_state_key] = suggestion_result.get("source", "rules")
                    for field, column in suggestion_result["mapping"].items():
                        st.session_state[selectbox_keys[field]] = column or SKIP_OPTION
                    if suggestion_result.get("source") in {"openai", "ollama"}:
                        st.success(suggestion_result.get("message", "AI suggestions are ready."))
                    else:
                        st.info(suggestion_result.get("message", "Using the existing header rules."))
            except requests.exceptions.RequestException as error:
                st.error("Could not reach the API for mapping suggestions. Make sure its terminal is running.")
                st.caption(str(error))

        suggestions = st.session_state[mapping_state_key]
        explanations = st.session_state[explanation_state_key]
        choices = [SKIP_OPTION] + headers
        selected_mapping = {}

        st.subheader("Confirm the column mapping")
        st.caption(
            "Suggestions are preselected. Change any dropdown that doesn't match."
        )

        for field, label in FIELD_LABELS.items():
            suggested_column = suggestions[field]
            default_index = (
                choices.index(suggested_column)
                if suggested_column in choices
                else 0
            )

            selected = st.selectbox(
                label,
                choices,
                index=default_index,
                key=selectbox_keys[field],
            )

            selected_mapping[field] = (
                None if selected == SKIP_OPTION else selected
            )

        if explanations:
            with st.expander("Why AI suggested these columns"):
                for field, label in FIELD_LABELS.items():
                    explanation = explanations.get(field, {})
                    if explanation:
                        st.write(
                            f"**{label}:** {explanation.get('confidence', 'unknown')} confidence — "
                            f"{explanation.get('reason', '')}"
                        )

        if st.button("Confirm mapping and load data"):
            if not selected_mapping["shipment_id"]:
                st.error("Choose a column for Shipment ID.")
            elif not selected_mapping["ship_date"]:
                st.error("Choose a column for Ship date.")
            else:
                chosen_columns = [
                    column
                    for column in selected_mapping.values()
                    if column is not None
                ]

                if len(chosen_columns) != len(set(chosen_columns)):
                    st.error("Each source column can map to only one field.")
                else:
                    form_data = {
                        "shipment_id_column": selected_mapping["shipment_id"] or "",
                        "origin_column": selected_mapping["origin"] or "",
                        "destination_column": selected_mapping["destination"] or "",
                        "ship_date_column": selected_mapping["ship_date"] or "",
                        "delivered_at_column": selected_mapping["delivered_at"] or "",
                        "status_column": selected_mapping["status"] or "",
                    }

                    mime_type = (
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                        if uploaded_file.name.lower().endswith(".xlsx")
                        else "text/csv"
                    )
                    files = {
                        "file": (
                            uploaded_file.name,
                            file_bytes,
                            mime_type,
                        )
                    }

                    try:
                        response = requests.post(
                            API_URL,
                            files=files,
                            data=form_data,
                            timeout=60,
                        )

                        if response.status_code >= 400:
                            st.error(f"Upload failed: {response.text}")
                        else:
                            result = response.json()

                            st.success(
                                f"Saved dataset {result['dataset_id']} "
                                f"from {result['filename']}"
                            )

                            first, second, third = st.columns(3)
                            first.metric("Rows received", result["rows_received"])
                            second.metric("Accepted", result["rows_accepted"])
                            third.metric("Rejected", result["rows_rejected"])

                            st.subheader("Confirmed column mapping")
                            st.json(result["column_mapping"])

                            st.subheader("Clean shipment rows")
                            st.dataframe(
                                result["accepted_rows"],
                                use_container_width=True,
                            )

                            st.subheader("Rows with problems")
                            if result["rejected_rows"]:
                                st.dataframe(
                                    result["rejected_rows"],
                                    use_container_width=True,
                                )
                            else:
                                st.write("No problems found.")

                    except requests.exceptions.RequestException as error:
                        st.error(
                            "Could not reach the API. Make sure its terminal is running."
                        )
                        st.caption(str(error))

st.divider()
st.subheader("Recent uploads")

try:
    history_response = requests.get(
        "http://127.0.0.1:8000/datasets",
        params={"limit": 20},
        timeout=20,
    )

    if history_response.status_code == 200:
        upload_history = history_response.json()["items"]

        if upload_history:
            st.dataframe(upload_history, use_container_width=True)
        else:
            st.info("No uploads yet.")
    else:
        st.error(f"Could not load history: {history_response.text}")

except requests.exceptions.RequestException:
    st.warning("Upload history is unavailable. Make sure the API is running.")
