"""
Memory Chatbot using Streamlit + LangChain + Groq + LangGraph + LangMem.

Short-term memory:
    Remembers the current chat using thread_id.

Long-term memory:
    Remembers important user facts across chats using user_id.

LLM:
    Groq Qwen model.

Embeddings:
    Local HuggingFace embeddings.
    No OpenAI API key is required.

Run:
    streamlit run memory_chatbot.py
"""

import os
import uuid

import streamlit as st
from dotenv import load_dotenv

from langchain_groq import ChatGroq
from langchain_huggingface import HuggingFaceEmbeddings
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent
from langgraph.store.memory import InMemoryStore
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
    "Long-term memory remembers you across chats."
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

# Short-term memory:
# Saves conversation state for the current thread.
checkpointer = MemorySaver()

# Local embeddings:
# No OpenAI API key required.
embeddings = HuggingFaceEmbeddings(
    model_name="sentence-transformers/all-MiniLM-L6-v2"
)

# Long-term memory:
# Saves user-specific memories across chats.
store = InMemoryStore(
    index={
        "dims": 384,
        "embed": embeddings,
    }
)


# ----------------------------
# Memory tools
# ----------------------------

manage_memory = create_manage_memory_tool(
    namespace=("memories", "{user_id}")
)

search_memory = create_search_memory_tool(
    namespace=("memories", "{user_id}")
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

agent = create_react_agent(
    model=llm,
    tools=[
        manage_memory,
        search_memory,
    ],
    prompt=(
        "You are a helpful personal AI assistant.\n\n"
        "Use search_memory when past user information can help you answer.\n"
        "Use manage_memory to save durable user facts or preferences.\n\n"
        "Save only durable information, such as:\n"
        "- Name\n"
        "- Location\n"
        "- Learning goals\n"
        "- Skills\n"
        "- Preferences\n\n"
        "Do not save temporary questions or ordinary conversation.\n"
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