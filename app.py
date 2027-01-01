"""
Agent Memory Store - A Databricks App powered by Lakebase.

This Streamlit app demonstrates how to use Lakebase (managed Postgres) as
persistent memory for an AI agent. It stores three things:

  1. Conversations   - chat session metadata (title, timestamps)
  2. Messages        - every user and assistant message, ordered by time
  3. Memories        - long-term facts extracted from conversations

The app connects to Lakebase using OAuth tokens that the Databricks SDK
rotates automatically, so credentials never expire.
"""

import uuid
import streamlit as st
from db import get_pool

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Agent Memory Store",
    page_icon="🧠",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------
pool = get_pool()


def run_query(sql: str, params: tuple = ()):
    """Run a SELECT and return all rows."""
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def run_command(sql: str, params: tuple = ()):
    """Run an INSERT / UPDATE / DELETE and commit."""
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
        conn.commit()


# ---------------------------------------------------------------------------
# Conversation helpers
# ---------------------------------------------------------------------------

def list_conversations():
    """Return all conversations, newest first."""
    return run_query(
        "SELECT id, title, created_at FROM conversations ORDER BY updated_at DESC"
    )


def create_conversation(title: str = "New conversation") -> str:
    """Create a conversation and return its ID."""
    cid = str(uuid.uuid4())
    run_command(
        "INSERT INTO conversations (id, title) VALUES (%s, %s)",
        (cid, title),
    )
    return cid


def delete_conversation(cid: str):
    """Delete a conversation and its messages (CASCADE)."""
    run_command("DELETE FROM conversations WHERE id = %s", (cid,))


def get_messages(cid: str):
    """Return messages for a conversation, oldest first."""
    return run_query(
        "SELECT role, content, created_at FROM messages "
        "WHERE conversation_id = %s ORDER BY created_at",
        (cid,),
    )


def add_message(cid: str, role: str, content: str):
    """Add a message and touch the conversation timestamp."""
    run_command(
        "INSERT INTO messages (conversation_id, role, content) VALUES (%s, %s, %s)",
        (cid, role, content),
    )
    run_command(
        "UPDATE conversations SET updated_at = CURRENT_TIMESTAMP WHERE id = %s",
        (cid,),
    )


# ---------------------------------------------------------------------------
# Memory helpers
# ---------------------------------------------------------------------------

def list_memories():
    """Return all long-term memories."""
    return run_query(
        "SELECT id, key, value, source, created_at, expires_at "
        "FROM memories ORDER BY created_at DESC"
    )


def add_memory(key: str, value: str, source: str = "manual"):
    """Upsert a memory (key is unique)."""
    run_command(
        "INSERT INTO memories (key, value, source) VALUES (%s, %s, %s) "
        "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, source = EXCLUDED.source",
        (key, value, source),
    )


def delete_memory(mid: int):
    """Delete a memory by ID."""
    run_command("DELETE FROM memories WHERE id = %s", (mid,))


# ---------------------------------------------------------------------------
# Simulated agent response
# ---------------------------------------------------------------------------

def agent_respond(user_msg: str, cid: str) -> str:
    """
    Simulate an agent that uses memory.

    In a production app you would call your LLM here, passing the
    conversation history and any relevant memories as context.
    This demo echoes the input and extracts a simple memory when the
    user types "remember: <key> = <value>".
    """
    lower = user_msg.lower().strip()

    # Check if the user wants to store a memory
    if lower.startswith("remember:"):
        parts = user_msg.split(":", 1)[1].strip()
        if "=" in parts:
            k, v = parts.split("=", 1)
            add_memory(k.strip(), v.strip(), source=f"conversation:{cid}")
            return f"Got it. I will remember that {k.strip()} = {v.strip()}."
        return "To save a memory, type: remember: key = value"

    # Check if the user is asking for a recalled memory
    if lower.startswith("recall:"):
        search_key = user_msg.split(":", 1)[1].strip()
        rows = run_query(
            "SELECT key, value FROM memories WHERE key ILIKE %s",
            (f"%{search_key}%",),
        )
        if rows:
            found = ", ".join(f"{r[0]} = {r[1]}" for r in rows)
            return f"Here is what I remember: {found}"
        return f"I have no memory matching '{search_key}'."

    # Default echo response
    return (
        f"You said: \"{user_msg}\". "
        "This is a demo agent. In production, replace this function with "
        "your LLM call (Foundation Model API, OpenAI Agents SDK, LangGraph, etc.)."
    )


# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------

st.title("Agent Memory Store")
st.caption("A Databricks App with Lakebase-backed persistent memory")

tab_chat, tab_memory, tab_about = st.tabs(["Chat", "Memories", "About"])

# ----- Chat tab -----------------------------------------------------------
with tab_chat:
    col_sidebar, col_main = st.columns([1, 3])

    with col_sidebar:
        st.subheader("Conversations")
        if st.button("New conversation", use_container_width=True):
            new_id = create_conversation()
            st.session_state["active_conversation"] = new_id
            st.rerun()

        convos = list_conversations()
        for c in convos:
            cid, title, created = c
            col_btn, col_del = st.columns([4, 1])
            with col_btn:
                if st.button(f"{title}", key=f"sel_{cid}", use_container_width=True):
                    st.session_state["active_conversation"] = cid
                    st.rerun()
            with col_del:
                if st.button("x", key=f"del_{cid}"):
                    delete_conversation(cid)
                    if st.session_state.get("active_conversation") == cid:
                        st.session_state.pop("active_conversation", None)
                    st.rerun()

    with col_main:
        active = st.session_state.get("active_conversation")
        if active:
            msgs = get_messages(active)
            for m in msgs:
                role, content, ts = m
                with st.chat_message(role):
                    st.write(content)

            user_input = st.chat_input("Type a message...")
            if user_input:
                # Save user message
                add_message(active, "user", user_input)
                # Generate and save agent response
                response = agent_respond(user_input, active)
                add_message(active, "assistant", response)
                st.rerun()
        else:
            st.info(
                "Select a conversation from the sidebar, or click "
                "'New conversation' to start one."
            )

# ----- Memories tab --------------------------------------------------------
with tab_memory:
    st.subheader("Long-term memories")
    st.caption(
        "Memories persist across conversations. An agent extracts facts here "
        "so it can recall them later. Try typing 'remember: name = Ashish' in the chat."
    )

    memories = list_memories()
    if memories:
        for mem in memories:
            mid, key, value, source, created, expires = mem
            col_info, col_rm = st.columns([5, 1])
            with col_info:
                st.markdown(f"**{key}** = {value}")
                st.caption(f"Source: {source} | Created: {created}")
            with col_rm:
                if st.button("Delete", key=f"delmem_{mid}"):
                    delete_memory(mid)
                    st.rerun()
    else:
        st.write("No memories stored yet. Chat with the agent to create some.")

    st.divider()
    st.subheader("Add a memory manually")
    with st.form("add_memory_form"):
        mk = st.text_input("Key", placeholder="e.g. favorite_color")
        mv = st.text_input("Value", placeholder="e.g. blue")
        if st.form_submit_button("Save memory"):
            if mk and mv:
                add_memory(mk, mv, source="manual")
                st.rerun()

# ----- About tab -----------------------------------------------------------
with tab_about:
    st.subheader("How it works")
    st.markdown(
        """
This app demonstrates three ideas:

**1. Lakebase as agent memory.**
Conversations, messages and long-term facts live in Lakebase Postgres.
The database scales to zero when idle, starts in under a second, and
syncs changes back to Delta Lake automatically.

**2. OAuth token rotation.**
The app never stores a static password. A custom `psycopg` connection
class calls the Databricks SDK to mint a fresh OAuth token (60-minute
lifetime) every time the connection pool opens a new connection.

**3. Databricks Apps deployment.**
The whole thing ships as a Databricks App: `app.yaml` defines the
Streamlit command and environment variables, `requirements.txt` lists
three dependencies, and `databricks apps deploy` handles the rest.

**Try it:**
- Type `remember: city = Pune` in the chat, then switch to the
  Memories tab to see the stored fact.
- Type `recall: city` to retrieve it.
- In production, replace the echo agent in `app.py` with your LLM
  of choice (Foundation Model API, OpenAI Agents SDK, LangGraph).
        """
    )
