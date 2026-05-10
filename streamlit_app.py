import streamlit as st
import pandas as pd
import re
import os
import requests
from dotenv import load_dotenv
from engine.category_selector import get_shipment_category
from engine.costing_engine import calculate_total_cost

load_dotenv()

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_SEARCH_LIMIT_PER_SESSION = 5

SERVICE_COST_TERMS = [
    "service cost",
    "costing",
    "cost",
    "vendor",
    "vendors",
    "supplier",
    "suppliers",
    "quotation",
    "rate",
    "rates",
    "packaging",
    "sterilization",
    "logistics",
    "quality",
    "warehousing",
    "warehouse",
    "shipment",
    "medical device",
    "healthcare equipment",
    "inspection",
    "audit",
    "documentation",
    "inventory",
    "distributor",
]

WEB_SEARCH_TERMS = [
    "near me",
    "nearby",
    "top 5",
    "find vendors",
    "find vendor",
    "search web",
    "market rate",
    "benchmark",
    "reasonable",
    "contact",
    "phone",
    "mobile",
    "reliability",
    "reliable",
    "trusted",
    "trustworthy",
]

SERVICE_EXPLAIN_TERMS = [
    "what is",
    "explain",
    "understand",
    "meaning",
    "difference between",
]

SERVICE_CATEGORY_TERMS = [
    "packaging",
    "sterilization",
    "logistics",
    "quality",
    "warehousing",
    "warehouse",
    "inspection",
    "audit",
    "documentation",
    "medical device",
    "healthcare equipment",
    "shipment",
]

VENDOR_DISCOVERY_TERMS = [
    "near me",
    "nearby",
    "top 5",
    "find vendors",
    "find vendor",
    "contact",
    "phone",
    "mobile",
    "reliability",
    "reliable",
    "trusted",
    "trustworthy",
]


def calculate_uploaded_costs(csv_dataframes, quantity):

    results = []

    for file_name, df in csv_dataframes:
        row = get_shipment_category(df, quantity)
        total_cost = calculate_total_cost(row, quantity)

        results.append(
            {
                "file": file_name,
                "shipment_category": row.get("shipment_category", "N/A"),
                "total_cost": float(total_cost),
            }
        )

    return results


def get_vendor_name(file_name):

    return (
        file_name
        .replace("_quotation_rates.csv", "")
        .replace("_rates.csv", "")
        .replace(".csv", "")
    )


def get_rate_value(row, rate_name):

    simple_column = f"{rate_name}_rate"

    if simple_column in row:
        return float(row[simple_column])

    if rate_name == "packaging":
        return float(
            row["pouch_rate_per_unit"]
            + row["label_rate_per_unit"]
            + row["carton_rate_per_unit"]
        )

    return None


def find_vendor_matches(question, csv_dataframes):

    question_lower = question.lower()
    vendor_matches = []

    for file_name, df in csv_dataframes:
        vendor_name = get_vendor_name(file_name)

        if vendor_name.lower() in question_lower or file_name.lower() in question_lower:
            vendor_matches.append((file_name, df))
            continue

        if "vendor_id" in df.columns:
            matched_rows = df[
                df["vendor_id"].astype(str).str.lower().apply(
                    lambda vendor_id: vendor_id in question_lower
                )
            ]

            if not matched_rows.empty:
                vendor_matches.append((file_name, matched_rows))

    return vendor_matches


def is_service_cost_question(question):

    question_lower = question.lower()

    return any(term in question_lower for term in SERVICE_COST_TERMS)


def is_vendor_discovery_question(question):

    question_lower = question.lower()

    return any(term in question_lower for term in VENDOR_DISCOVERY_TERMS)


def has_service_category(question):

    question_lower = question.lower()

    return any(term in question_lower for term in SERVICE_CATEGORY_TERMS)


def has_location_hint(question):

    question_lower = question.lower()

    if "near me" in question_lower:
        return False

    has_pin_code = bool(re.search(r"\b\d{5,6}\b", question_lower))
    has_near_location = bool(re.search(r"\b(?:near|nearby|in|around)\s+[a-z][a-z\s-]{2,}", question_lower))

    return has_pin_code or has_near_location


def validate_web_search_question(question):

    if not is_vendor_discovery_question(question):
        return None

    missing_items = []

    if not has_service_category(question):
        missing_items.append("service category, such as packaging, sterilization, logistics, quality, or warehousing")

    if not has_location_hint(question):
        missing_items.append("location, such as city, area, or PIN code")

    if missing_items:
        return "Please include " + " and ".join(missing_items) + " before I search the web."

    return None


def should_use_web_search(question):

    question_lower = question.lower()

    if not is_service_cost_question(question):
        return False

    needs_search = any(term in question_lower for term in WEB_SEARCH_TERMS)
    needs_explanation = any(term in question_lower for term in SERVICE_EXPLAIN_TERMS)
    asks_specific_uploaded_rate = any(
        term in question_lower
        for term in ["packaging cost", "sterilization cost", "logistics cost", "quality cost", "warehousing cost"]
    )

    return needs_search or (needs_explanation and not asks_specific_uploaded_rate)


def search_tavily(question, max_results=5):

    api_key = os.getenv("TAVILY_API_KEY")

    if not api_key:
        raise ValueError("Missing TAVILY_API_KEY in .env.")

    tavily_search_count = st.session_state.get("tavily_search_count", 0)

    if tavily_search_count >= TAVILY_SEARCH_LIMIT_PER_SESSION:
        raise ValueError(
            f"Tavily search limit reached for this session ({TAVILY_SEARCH_LIMIT_PER_SESSION})."
        )

    response = requests.post(
        TAVILY_SEARCH_URL,
        json={
            "api_key": api_key,
            "query": question,
            "search_depth": "basic",
            "max_results": max_results,
        },
        timeout=20,
    )
    response.raise_for_status()
    st.session_state["tavily_search_count"] = tavily_search_count + 1

    data = response.json()

    return data.get("results", [])


def extract_phone_numbers(text):

    phone_pattern = r"(?:\+?\d[\d\s().-]{7,}\d)"
    matches = re.findall(phone_pattern, text)

    cleaned_matches = []

    for match in matches:
        cleaned = re.sub(r"\s+", " ", match).strip(" .,-")
        digits = re.sub(r"\D", "", cleaned)

        if 8 <= len(digits) <= 15 and cleaned not in cleaned_matches:
            cleaned_matches.append(cleaned)

    return ", ".join(cleaned_matches)


def get_source_reliability(result):

    url = result.get("url", "").lower()
    score = result.get("score")

    if any(domain in url for domain in [".gov", ".edu", "iso.org", "fda.gov", "who.int"]):
        return "High: official or standards source"

    if score is not None and score >= 0.75:
        return "Medium-high: strong search match"

    if any(domain in url for domain in ["indiamart", "justdial", "tradeindia", "exportersindia"]):
        return "Medium: directory listing, verify directly"

    return "Medium: verify directly with vendor"


def build_web_answer(question):

    search_query = (
        f"{question} service cost vendor supplier contact phone official website"
    )
    results = search_tavily(search_query)

    if not results:
        return "I could not find relevant web results for that question.", []

    table_rows = []

    for result in results[:5]:
        result_text = " ".join(
            [
                result.get("title", ""),
                result.get("content", ""),
                result.get("url", ""),
            ]
        )

        table_rows.append(
            {
                "title": result.get("title", ""),
                "url": result.get("url", ""),
                "contact_numbers_found": extract_phone_numbers(result_text) or "Not found in search result",
                "reliability": get_source_reliability(result),
                "snippet": result.get("content", ""),
            }
        )

    answer = (
        "Here are the top web results I found. Contact numbers are shown only when they appear "
        "in the search result text. Verify each vendor directly before making a decision."
    )

    return answer, table_rows


def build_rag_answer(question, csv_dataframes, quantity):

    quantity_match = re.search(r"\b\d+\b", question)
    answer_quantity = int(quantity_match.group()) if quantity_match else quantity
    question_lower = question.lower()
    table_rows = []

    if not is_service_cost_question(question):
        return (
            "I can help only with service-cost topics such as vendors, quotations, "
            "rates, packaging, sterilization, logistics, quality, warehousing, and benchmarks.",
            [],
        )

    if should_use_web_search(question):
        validation_error = validate_web_search_question(question)

        if validation_error:
            return validation_error, []

        return build_web_answer(question)

    if any(term in question_lower for term in ["available vendor", "available vendors", "list vendor", "list vendors", "who is", "who are"]):
        vendor_names = [get_vendor_name(file_name) for file_name, _ in csv_dataframes]
        answer = "Available vendors are: " + ", ".join(vendor_names) + "."

        return answer, [
            {
                "vendor": get_vendor_name(file_name),
                "file": file_name,
            }
            for file_name, _ in csv_dataframes
        ]

    previous_best = st.session_state.get("last_best_option")
    if previous_best and any(term in question_lower for term in ["why", "reason"]):
        answer = (
            f"{previous_best['file']} was selected because it had the lowest total service cost "
            f"for {previous_best['quantity']} units: {previous_best['total_cost']}."
        )

        return answer, []

    rate_names = [
        "packaging",
        "sterilization",
        "logistics",
        "quality",
        "warehousing",
    ]
    requested_rate = next(
        (rate_name for rate_name in rate_names if rate_name in question_lower),
        None,
    )

    if requested_rate:
        vendor_matches = find_vendor_matches(question, csv_dataframes)
        selected_dataframes = vendor_matches or csv_dataframes

        for file_name, df in selected_dataframes:
            row = get_shipment_category(df, answer_quantity)
            rate_value = get_rate_value(row, requested_rate)

            if rate_value is None:
                raise KeyError(f"{requested_rate}_rate")

            table_rows.append(
                {
                    "vendor": get_vendor_name(file_name),
                    "shipment_category": row.get("shipment_category", "N/A"),
                    f"{requested_rate}_rate": rate_value,
                }
            )

        if vendor_matches:
            answer = (
                f"The {requested_rate} cost for {answer_quantity} units is shown below "
                f"for the matched vendor."
            )
        elif "vendor" in question_lower:
            answer = (
                "I could not find that specific vendor in the uploaded CSVs. "
                f"I do not see a matching vendor name or `vendor_id` value, so here are the {requested_rate} rates for all uploaded vendors."
            )
        else:
            answer = (
                f"Here are the {requested_rate} rates for {answer_quantity} units "
                "from the uploaded vendors."
            )

        return answer, table_rows

    if any(term in question_lower for term in ["better", "best", "cheapest", "lowest", "option", "compare", "comparison"]):
        costs = calculate_uploaded_costs(csv_dataframes, answer_quantity)
        sorted_costs = sorted(costs, key=lambda item: item["total_cost"])
        best_option = sorted_costs[0]

        answer = (
            f"The better option for {answer_quantity} units is **{best_option['file']}** "
            f"with a total service cost of **{best_option['total_cost']}** "
            f"in the **{best_option['shipment_category']}** shipment category."
        )

        st.session_state["last_best_option"] = {
            **best_option,
            "quantity": answer_quantity,
        }

        return answer, sorted_costs

    else:
        answer = (
            "I can answer questions about available vendors, best option, total cost comparison, "
            "and individual rates like packaging, sterilization, logistics, quality, or warehousing."
        )

        return answer, []


st.set_page_config(
    page_title="Service Costing RAG",
    layout="wide"
)

st.title("Service Costing RAG")

st.divider()

if "chat_history" not in st.session_state:
    st.session_state["chat_history"] = []

if "last_costs" not in st.session_state:
    st.session_state["last_costs"] = []

if "tavily_search_count" not in st.session_state:
    st.session_state["tavily_search_count"] = 0

uploaded_files = st.file_uploader(
    "Upload CSV or PDF",
    type=["csv", "pdf"],
    accept_multiple_files=True
)

quantity = st.number_input(
    "Enter Product Quantity",
    min_value=1,
    value=100
)

csv_dataframes = []

if uploaded_files:

    st.success(
        f"Uploaded {len(uploaded_files)} file(s)"
    )

    for uploaded_file in uploaded_files:

        st.write(f"Uploaded: {uploaded_file.name}")

        if uploaded_file.name.lower().endswith(".csv"):

            df = pd.read_csv(uploaded_file)
            csv_dataframes.append((uploaded_file.name, df))

            st.subheader(f"CSV Preview: {uploaded_file.name}")

            st.dataframe(df)

if st.button("Calculate Service Cost"):

    if not csv_dataframes:
        st.error(
            "Upload at least one CSV rate card before calculating. PDF uploads are shown, but PDF costing extraction is not implemented yet."
        )
    else:
        try:
            for result in calculate_uploaded_costs(csv_dataframes, quantity):
                st.success(
                    f"{result['file']}: Total service cost for {quantity} units is {result['total_cost']}"
                )
        except KeyError as error:
            st.error(
                f"Missing required column {error}."
            )
        except ValueError as error:
            st.error(
                str(error)
            )

st.subheader("RAG Chat")

for message in st.session_state["chat_history"]:
    with st.chat_message(message["role"]):
        st.write(message["content"])

question = st.chat_input("Ask about service costs, vendors, rates, or nearby suppliers")

if question:

    st.session_state["chat_history"].append(
        {
            "role": "user",
            "content": question,
        }
    )

    with st.chat_message("user"):
        st.write(question)

    with st.chat_message("assistant"):
        if not is_service_cost_question(question):
            answer = (
                "I can help only with service-cost topics such as vendors, quotations, "
                "rates, packaging, sterilization, logistics, quality, warehousing, and benchmarks."
            )
            st.warning(answer)
        elif not csv_dataframes and not should_use_web_search(question):
            answer = "Upload at least one CSV rate card before asking this service-cost question."
            st.error(answer)
        else:
            try:
                answer, costs = build_rag_answer(question, csv_dataframes, quantity)
                st.write(answer)
                if costs:
                    results_df = pd.DataFrame(costs)

                    if "total_cost" in results_df.columns:
                        results_df = results_df.sort_values("total_cost")

                    st.dataframe(results_df)
                st.session_state["last_costs"] = costs
            except KeyError as error:
                answer = f"Missing required column {error}."
                st.error(answer)
            except ValueError as error:
                answer = str(error)
                st.error(answer)
            except requests.RequestException as error:
                answer = f"Tavily search failed: {error}"
                st.error(answer)

    st.session_state["chat_history"].append(
        {
            "role": "assistant",
            "content": answer,
        }
    )
