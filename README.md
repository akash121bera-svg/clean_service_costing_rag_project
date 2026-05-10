# Clean Service Costing RAG Project

A Streamlit proof of concept for service costing with vendor data, category-specific costing logic, and optional Tavily web search.

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```powershell
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and add your API keys:

```powershell
GOOGLE_API_KEY=
TAVILY_API_KEY=
```

## Run

```powershell
streamlit run streamlit_app.py
```

