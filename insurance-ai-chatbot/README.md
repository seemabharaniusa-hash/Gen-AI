# Insurance Policy Assistant

A small insurance-document chatbot using retrieval-augmented generation (RAG), LangChain, and a LangGraph workflow. It searches local policy documents and answers using the retrieved text. The included policy is fictional test data, not real insurance guidance.

## Requirements

- Python 3.10 or newer
- An API key for the AI provider

## Run on Windows (PowerShell)

```powershell
$env:OPENAI_API_KEY = "your-api-key"
python -m pip install -r requirements.txt
python server.py
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in your browser. Stop the server with `Ctrl+C`.

## Add your own policies

Place `.txt`, `.md`, or text-based `.pdf` policy documents in the `policies` folder, then restart the app. The documents are chunked and indexed for semantic search the first time a question is asked. The sample `demo-policy.txt` is fictional and must not be used to make payment or coverage decisions. Do not add sensitive personal information unless you understand and accept that relevant document excerpts may be sent to your configured AI provider.

## How it works

1. LangChain loads and splits local policy documents.
2. OpenAI embeddings index the chunks in an in-memory vector store.
3. A LangGraph workflow retrieves relevant chunks, then generates a grounded answer using the prompt in `prompts.py`.
4. The response includes the names of the source documents (and PDF page numbers when available).

The assistant should not guess missing policy details. Verify all real payment dates and coverage decisions with your insurer or billing statement.

## Continuous integration

GitHub Actions runs the unit tests and compiles the Python modules on pushes and pull requests that change this project. The workflow can also be started manually from the repository's Actions tab.

## Configuration

The app defaults to OpenAI's API and the `gpt-4o-mini` model. Set these optional environment variables before starting the server to use a different model or compatible endpoint:

```powershell
$env:OPENAI_MODEL = "gpt-4o-mini"
$env:OPENAI_BASE_URL = "https://api.openai.com/v1"
```

Keep your API key private. Do not put it in `app.js`, `index.html`, or any other browser-side file. API usage may incur provider charges.
