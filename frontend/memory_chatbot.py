"""
Memory Chatbot using Streamlit + LangChain + Groq + LangGraph + LangMem.

Short-term memory:
    Remembers the current chat using thread_id.

Long-term memory:
    Saves durable user facts across chats in database/users.db.

LLM:
    Groq Qwen model.

Run:
    streamlit run memory_chatbot.py
"""

import os
import sqlite3
import uuid
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from langchain.agents import create_agent
from langchain_groq import ChatGroq
from langgraph.checkpoint.memory import MemorySaver
from langgraph.store.sqlite import SqliteStore
from langmem import (
    create_manage_memory_tool,
    create_search_memory_tool,
)

# Load environment variables from .env
load_dotenv()

# ----------------------------
# Page setup
# ----------------------------

st.set_page_config(
    page_title="Memory Chatbot",
    page_icon="🧠",
    layout="centered",
)

st.title("🧠 Memory Chatbot")
st.caption(
    "Short-term memory remembers this chat. "
    "Your name is remembered across chats."
)


# ----------------------------
# Check API key
# ----------------------------

if not os.getenv("GROQ_API_KEY"):
    st.error(
        "GROQ_API_KEY is missing. "
        "Please add it to your .env file."
    )
    st.stop()


# ----------------------------
# Memory stores
# ----------------------------

# Preserve the checkpointer and SQLite store across Streamlit reruns.
@st.cache_resource
def get_memory_resources() -> tuple[MemorySaver, SqliteStore]:
    checkpointer = MemorySaver()
    database_path = Path(__file__).resolve().parents[1] / "database" / "users.db"
    connection = sqlite3.connect(
        database_path,
        check_same_thread=False,
        isolation_level=None,
    )
    store = SqliteStore(connection)
    store.setup()
    return checkpointer, store


checkpointer, store = get_memory_resources()

manage_memory = create_manage_memory_tool(
    namespace=("memories", "{user_id}"),
    instructions=(
        "Save durable facts the user shares, especially their name. "
        "Update an existing memory when the user corrects a fact."
    ),
    store=store,
)

search_memory = create_search_memory_tool(
    namespace=("memories", "{user_id}"),
    store=store,
)


# ----------------------------
# Groq chat model
# ----------------------------

llm = ChatGroq(
    model=os.getenv(
        "GROQ_MODEL",
        "qwen/qwen3.8-27b",
    ),
    temperature=0,
)


# ----------------------------
# Chatbot agent
# ----------------------------

agent = create_agent(
    model=llm,
    tools=[manage_memory, search_memory],
    system_prompt=(
        "You are a helpful personal AI assistant.\n\n"
        "When the user shares their name or asks you to remember a durable fact, "
        "save it with manage_memory before replying.\n"
        "Use search_memory before answering questions about what you remember "
        "from previous conversations.\n"
        "Keep answers short and helpful."
    ),
    checkpointer=checkpointer,
    store=store,
)


# ----------------------------
# Session state
# ----------------------------

if "user_id" not in st.session_state:
    st.session_state.user_id = "user_123"

if "thread_id" not in st.session_state:
    st.session_state.thread_id = str(uuid.uuid4())

if "messages" not in st.session_state:
    st.session_state.messages = []


# ----------------------------
# Sidebar
# ----------------------------

with st.sidebar:
    st.header("Chat Settings")

    user_id = st.text_input(
        "User ID",
        value=st.session_state.user_id,
    )

    if st.button("Start New Chat"):
        st.session_state.thread_id = str(uuid.uuid4())
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.write(f"**User ID:** `{user_id}`")
    st.write(f"**Thread ID:** `{st.session_state.thread_id}`")

    st.info(
        "Use the same User ID to test long-term memory.\n\n"
        "Click **Start New Chat** to create a new chat thread."
    )


st.session_state.user_id = user_id


# ----------------------------
# Chat history UI
# ----------------------------

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.write(message["content"])


# ----------------------------
# Chat input
# ----------------------------

user_input = st.chat_input("Type your message...")

if user_input:
    st.session_state.messages.append(
        {
            "role": "user",
            "content": user_input,
        }
    )

    with st.chat_message("user"):
        st.write(user_input)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = agent.invoke(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": user_input,
                        }
                    ]
                },
                config={
                    "configurable": {
                        "user_id": st.session_state.user_id,
                        "thread_id": st.session_state.thread_id,
                    }
                },
            )

            reply = result["messages"][-1].content

        st.write(reply)

    st.session_state.messages.append(
        {
            "role": "assistant",
            "content": reply,
        }
    )