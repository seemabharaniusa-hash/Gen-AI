import os
from pathlib import Path
from typing import TypedDict

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.graph import END, START, StateGraph
from openai import OpenAIError
from pypdf import PdfReader

from prompts import INSURANCE_SYSTEM_PROMPT


ROOT = Path(__file__).parent
POLICIES_DIR = ROOT / "policies"
MAX_CONTEXT_CHARS = 12000

_compiled_graph = None


class InsuranceState(TypedDict):
    question: str
    history: list[BaseMessage]
    raw_history: list[dict]
    documents: list[Document]
    answer: str


def load_policy_documents():
    documents = []
    for path in sorted(POLICIES_DIR.iterdir()):
        if path.suffix.lower() in (".txt", ".md"):
            text = path.read_text(encoding="utf-8").strip()
            if text:
                documents.append(Document(page_content=text, metadata={"source": path.name}))
        elif path.suffix.lower() == ".pdf":
            for page_number, page in enumerate(PdfReader(str(path)).pages):
                text = (page.extract_text() or "").strip()
                if text:
                    documents.append(
                        Document(
                            page_content=text,
                            metadata={"source": path.name, "page": page_number},
                        )
                    )

    if not documents:
        raise ValueError("No policy documents found. Add a .txt, .md, or .pdf file to policies/.")
    splitter = RecursiveCharacterTextSplitter(chunk_size=900, chunk_overlap=120)
    return splitter.split_documents(documents)


def _to_langchain_messages(messages):
    converted = []
    for message in messages:
        if message["role"] == "user":
            converted.append(HumanMessage(content=message["content"]))
        else:
            converted.append(AIMessage(content=message["content"]))
    return converted


def _source_label(document):
    source = Path(document.metadata.get("source", "policy document")).name
    page = document.metadata.get("page")
    if page is not None:
        return "{} (page {})".format(source, page + 1)
    return source


def _build_graph():
    chunks = load_policy_documents()
    embeddings = OpenAIEmbeddings()
    vector_store = InMemoryVectorStore.from_documents(chunks, embeddings)
    retriever = vector_store.as_retriever(search_kwargs={"k": 4})
    model = ChatOpenAI(
        model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
        temperature=0,
    )

    def retrieve(state):
        question = state["question"]
        history_context = " ".join(
            message["content"]
            for message in state.get("raw_history", [])[-4:]
            if message["role"] == "user"
        )
        search_query = (history_context + " " + question).strip()
        return {"documents": retriever.invoke(search_query)}

    def answer(state):
        documents = state["documents"]
        if not documents:
            return {
                "answer": (
                    "I couldn't find this in the provided policy documents. "
                    "Please check your policy or contact your insurer's billing team."
                )
            }

        context_parts = []
        remaining = MAX_CONTEXT_CHARS
        for document in documents:
            excerpt = document.page_content[:remaining]
            context_parts.append("[Source: {}]\n{}".format(_source_label(document), excerpt))
            remaining -= len(excerpt)
            if remaining <= 0:
                break

        prompt = [
            ("system", INSURANCE_SYSTEM_PROMPT.format(context="\n\n".join(context_parts))),
            *state["history"][:-1],
            ("human", state["question"]),
        ]
        response = model.invoke(prompt)
        if not isinstance(response.content, str) or not response.content.strip():
            raise ValueError("The AI model returned an empty answer.")
        return {"answer": response.content}

    workflow = StateGraph(InsuranceState)
    workflow.add_node("retrieve_policy", retrieve)
    workflow.add_node("answer_from_policy", answer)
    workflow.add_edge(START, "retrieve_policy")
    workflow.add_edge("retrieve_policy", "answer_from_policy")
    workflow.add_edge("answer_from_policy", END)
    return workflow.compile()


def answer_question(messages):
    global _compiled_graph
    if _compiled_graph is None:
        try:
            _compiled_graph = _build_graph()
        except OpenAIError as error:
            raise OSError("Could not initialize policy search: {}".format(error)) from error

    history = _to_langchain_messages(messages)
    question = messages[-1]["content"]
    try:
        result = _compiled_graph.invoke(
            {
                "question": question,
                "history": history,
                "raw_history": messages[:-1],
                "documents": [],
                "answer": "",
            }
        )
    except OpenAIError as error:
        raise OSError("AI provider request failed: {}".format(error)) from error

    sources = []
    for document in result["documents"]:
        label = _source_label(document)
        if label not in sources:
            sources.append(label)
    return {"reply": result["answer"], "sources": sources}
