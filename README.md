<<<<<<< HEAD

# WasteWise AI

## Project Overview

WasteWise AI is an AI-assisted e-waste recovery and repurposing decision-support system.

It aims to help organizations assess discarded electrical and electronic equipment, identify potentially reusable components, and evaluate suitable recovery pathways.

The system explores four recovery outcomes:

1. Repair candidate
2. Parts-recovery candidate
3. Component repurposing and product ideation
4. Specialist inspection or recycling

WasteWise AI is a decision-support prototype. It does not certify electrical safety or replace qualified technicians.

## Core Architecture

The planned architecture combines:

- **Generative AI:** Local Qwen3 Instruct model through Ollama.
- **Machine Learning:** TF-IDF and Multinomial Naive Bayes baseline classifier.
- **Safety Screening:** Preliminary keyword-based hazard indicator detection.
- **Constraint Evaluation:** Python-based budget, turnaround and safety checks.
- **Application Interface:** Streamlit.
- **Database:** SQLite.
- **Knowledge Resources:** Repair and component repurposing knowledge bases.
- **Integration:** Model Context Protocol (MCP), planned for controlled tool integration.

The local language model supports reasoning and response generation. Deterministic Python functions are intended to handle numerical constraint checks.

## Current Implementation Status

### Completed

- Project foundation and Python environment.
- Initial illustrative e-waste case dataset.
- Component catalogue.
- Repair and repurposing knowledge datasets.
- Naive Bayes baseline classifier.
- SQLite database and backend services.
- Streamlit case-entry interface.
- Local Ollama integration with Qwen3 Instruct.
- Preliminary keyword-based safety screening.
- Deterministic budget and turnaround constraint evaluator.
- Initial automated tests.

### In Progress

- Integration of AI assessment with backend services.
- Validation of AI-generated recommendations.
- Integration of safety screening and constraint evaluation into the assessment workflow.
- Phase 5 testing and verification.

### Planned

- Computer Vision for visible equipment and component identification.
- Retrieval-Augmented Generation (RAG).
- Constraint-aware AI agent and MCP tool integration.
- Component recovery and repurposing recommendations.
- Dashboard and analytics.
- End-to-end testing and validation.
- Technical documentation and demonstration.

## Technology Stack

- Python 3.11
- Streamlit
- Ollama
- Qwen3 Instruct
- scikit-learn
- pandas
- SQLite
- MCP
- pytest

## Project Structure

```text
wastewise-ai/
├── agent/
├── backend/
├── config/
├── data/
├── frontend/
├── knowledge/
├── models/
├── mcp_server/
├── tests/
├── artifacts/
├── app.py
├── requirements.txt
└── README.md
```

## Running the Application

Activate the virtual environment:

```powershell
.\venv\Scripts\Activate.ps1
```

Run the Streamlit application:

```powershell
python -m streamlit run app.py
```

Ensure Ollama is installed and the configured Qwen3 Instruct model is available locally before using LLM functionality.

## Running Tests

Run the automated test suite:

```powershell
python -m pytest -q
```

## Data and Validation Limitations

The initial case dataset and knowledge entries contain illustrative examples. They are not a substitute for verified engineering measurements or field-tested recovery records.

The baseline classifier has only been evaluated on this small illustrative dataset. Its reported performance must not be interpreted as validated real-world accuracy.

Safety screening is preliminary keyword-based screening. Failure to detect a warning indicator does not establish that equipment is safe.

All electrical repair, testing, and component reuse decisions require qualified technician inspection and approval.

## Project Objective

The long-term objective is to develop a practical AI-assisted system that supports e-waste recovery, component reuse, repair planning, and circular-economy decision-making.
=======
# wastewise-ai
AI-powered e-waste assessment and recovery decision-support system.
>>>>>>> f161ec01431356db1118b9cd5ef1c775e70c141d
