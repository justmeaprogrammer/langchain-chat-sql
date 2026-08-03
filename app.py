import streamlit as st  
from pathlib import Path
from langchain_classic.agents import create_sql_agent
from langchain_groq import ChatGroq
import sqlite3
from sqlalchemy import create_engine
from langchain_classic.sql_database import SQLDatabase
from langchain_community.agent_toolkits.sql.toolkit import SQLDatabaseToolkit
from langchain_classic.agents import AgentType
from langchain_community.callbacks.streamlit import StreamlitCallbackHandler
from langchain_nvidia_ai_endpoints import ChatNVIDIA


st.set_page_config(page_title="Langchain:Chat SQL", page_icon="◆", layout="centered")

# ---------------------------------------------------------------------------
# DATABASE CONSOLE THEME
# ---------------------------------------------------------------------------
st.markdown("""
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600;700&display=swap" rel="stylesheet">

<style>
:root {
    --bg: #0a0e14;
    --panel: #10161f;
    --panel-2: #151d29;
    --grid-line: rgba(45, 212, 191, 0.06);
    --border: #232d3b;
    --teal: #2dd4bf;
    --teal-dim: #14524b;
    --amber: #f0b429;
    --text: #d7dee8;
    --text-dim: #6b7a90;
}

html, body, [class*="css"] {
    font-family: 'Sora', sans-serif;
    color: var(--text);
}

.stApp {
    background-color: var(--bg);
    background-image:
        linear-gradient(var(--grid-line) 1px, transparent 1px),
        linear-gradient(90deg, var(--grid-line) 1px, transparent 1px);
    background-size: 28px 28px;
}

#MainMenu, footer {visibility: hidden;}
header[data-testid="stHeader"] {
    background: transparent;
}

h1 { color: var(--text) !important; }

/* ---- Header: looks like a connection/schema panel ---- */
.db-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 16px;
    padding: 18px 24px;
    background: var(--panel);
    border: 1px solid var(--border);
    border-left: 3px solid var(--teal);
    border-radius: 6px;
    margin-bottom: 22px;
    animation: fadeIn 0.5s ease;
}
.db-header .left { display: flex; align-items: center; gap: 12px; }
.db-header .table-icon {
    width: 34px; height: 34px; min-width: 34px;
    border-radius: 5px;
    background: var(--teal-dim);
    border: 1px solid var(--teal);
    display: flex; align-items: center; justify-content: center;
    font-family: 'JetBrains Mono', monospace;
    color: var(--teal);
    font-size: 16px;
}
.db-header h1 {
    font-size: 1rem;
    font-weight: 600;
    margin: 0;
    letter-spacing: 0.2px;
}
.db-header p {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.72rem;
    color: var(--text-dim);
    margin: 2px 0 0 0;
    letter-spacing: 0.4px;
}
.db-header .cursor-blink {
    display: inline-block;
    width: 7px; height: 14px;
    background: var(--teal);
    margin-left: 6px;
    animation: blink 1.1s step-start infinite;
    vertical-align: middle;
}

/* ---- Status row: styled like schema/table metadata tags ---- */
.status-row {
    display: flex;
    gap: 8px;
    margin-bottom: 20px;
    animation: fadeIn 0.6s ease;
}
.status-pill {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.7rem;
    padding: 5px 10px;
    border-radius: 4px;
    border: 1px solid var(--border);
    background: var(--panel);
    color: var(--text-dim);
    display: flex;
    align-items: center;
    gap: 6px;
}
.status-pill .dot {
    width: 6px; height: 6px;
    border-radius: 50%;
    background: var(--teal);
    box-shadow: 0 0 0 0 rgba(45,212,191, 0.6);
    animation: pulse 2s infinite;
}
.status-pill b { color: var(--text); font-weight: 600; }

/* ---- Chat bubbles: look like table rows ---- */
[data-testid="stChatMessage"] {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 2px 4px;
    margin-bottom: 8px;
    animation: fadeIn 0.35s ease;
    position: relative;
}
[data-testid="stChatMessage"]:hover {
    border-color: var(--teal-dim);
}
[data-testid="stChatMessageContent"] p,
[data-testid="stChatMessageContent"] {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.88rem !important;
}

/* ---- Chat input ---- */
[data-testid="stChatInput"] {
    border-top: 1px solid var(--border);
    padding-top: 10px;
}
[data-testid="stChatInput"] textarea {
    font-family: 'JetBrains Mono', monospace !important;
    background: var(--panel) !important;
    color: var(--text) !important;
    border: 1px solid var(--border) !important;
    border-radius: 6px !important;
}
[data-testid="stChatInput"] textarea::placeholder {
    color: var(--text-dim) !important;
}

/* ---- Sidebar ---- */
section[data-testid="stSidebar"] {
    background: var(--panel);
    border-right: 1px solid var(--border);
}
section[data-testid="stSidebar"] * {
    color: var(--text) !important;
}
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] .stRadio label {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.76rem !important;
    color: var(--text-dim) !important;
}
section[data-testid="stSidebar"] h5 {
    font-family: 'JetBrains Mono', monospace !important;
    color: var(--teal) !important;
    letter-spacing: 0.6px;
}
section[data-testid="stSidebar"] input {
    background: var(--panel-2) !important;
    border: 1px solid var(--border) !important;
    border-radius: 5px !important;
    font-family: 'JetBrains Mono', monospace !important;
}
section[data-testid="stSidebar"] .streamlit-expanderHeader {
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.78rem !important;
    background: var(--panel-2) !important;
    border-radius: 5px !important;
    border: 1px solid var(--border) !important;
}
section[data-testid="stSidebar"] button {
    background: var(--teal-dim) !important;
    color: var(--teal) !important;
    border: 1px solid var(--teal) !important;
    border-radius: 5px !important;
    font-family: 'JetBrains Mono', monospace !important;
    font-size: 0.74rem !important;
}

@keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to { opacity: 1; transform: translateY(0); }
}
@keyframes blink {
    50% { opacity: 0; }
}
@keyframes pulse {
    0% { box-shadow: 0 0 0 0 rgba(45,212,191, 0.5); }
    70% { box-shadow: 0 0 0 6px rgba(45,212,191, 0); }
    100% { box-shadow: 0 0 0 0 rgba(45,212,191, 0); }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="db-header">
    <div class="left">
        <div class="table-icon">DB</div>
        <div>
            <h1>langchain_sql<span class="cursor-blink"></span></h1>
            <p>SELECT * FROM natural_language -&gt; sql_execution;</p>
        </div>
    </div>
</div>
""", unsafe_allow_html=True)

LOCALDB="USE_LOCALDB"
MYSQL="USE_SQL"

with st.sidebar:
    st.markdown("##### -- connection_settings")
    with st.expander("⚙  database & api configuration", expanded=False):
        radio_opt = ["Use sqlite 3 database-student.db","connect to your SQL Database"]
        selected_opt = st.radio(label="Choose the DB which you want to chat",options=radio_opt)

        if radio_opt.index(selected_opt)==1:
            db_uri = MYSQL
            mysql_host= st.text_input("Provide MySQL host")
            mysql_user = st.text_input("Provide MySQL user")
            mysql_pass = st.text_input("password",type="password")
            mysql_db = st.text_input("MySQL Database")

        else:
            db_uri=LOCALDB

        api_key = st.text_input("Enter Geoq API key:",type="password")


if not db_uri:
    st.info("Please Enter database information")
    
if not api_key:
    st.info("Please provide groq api key")
    st.stop() 

###LLM model

llm = ChatGroq(model="llama-3.3-70b-versatile", groq_api_key=api_key, streaming=True)


@st.cache_resource(ttl='2h')
def configure_db(db_uri,mysql_host=None,mysql_user=None,mysql_pass=None,mysql_db=None):
    if db_uri==LOCALDB:
        db_file_path = (Path(__file__).parent/"student.db").absolute()
        print(db_file_path)
        creator = lambda: sqlite3.connect(f"file:{db_file_path}?mode=ro",uri=True)
        return SQLDatabase(create_engine("sqlite:///",creator=creator))
    
    elif db_uri==MYSQL:
        if not(mysql_host and mysql_user and mysql_pass and mysql_db):
            st.error("Please provide all Mysql connection details")
            st.stop()
        return SQLDatabase(create_engine(f"mysql+mysqlconnector://{mysql_user}:{mysql_pass}@{mysql_host}/{mysql_db}"))
    
        
if db_uri==MYSQL:
    db = configure_db(db_uri,mysql_host,mysql_user,mysql_pass,mysql_db)
else:
    db = configure_db(db_uri)


st.markdown(f"""
<div class="status-row">
    <div class="status-pill"><span class="dot"></span> db: <b>{"sqlite (local)" if db_uri==LOCALDB else "mysql (remote)"}</b></div>
    <div class="status-pill"><span class="dot"></span> model: <b>llama-3.3-70b-versatile</b></div>
    <div class="status-pill"><span class="dot"></span> status: <b>connected</b></div>
</div>
""", unsafe_allow_html=True)

##Toolkit

toolkit = SQLDatabaseToolkit(db=db,llm=llm)

agent = create_sql_agent(
    llm=llm,
    toolkit=toolkit,
    verbose=True,
    agent_type = AgentType.ZERO_SHOT_REACT_DESCRIPTION,
    max_iterations=10,
    max_execution_time=60,
    handle_parsing_error=True
)

if "messages" not in st.session_state or st.sidebar.button("Clear Message History"):
    st.session_state['messages']=[{"role":"assistant","content":"How can i help you?"}]
    
for msg in st.session_state.messages:
    st.chat_message(msg["role"]).write(msg["content"])


user_query = st.chat_input(placeholder="Ask Anything from Database")

if user_query:
    st.session_state.messages.append({"role":"user","content":user_query})
    st.chat_message("user").write(user_query)
    
    with st.chat_message("assistant"):
        streamlit_callback = StreamlitCallbackHandler(st.container())
        response=agent.run(user_query,callbacks=[streamlit_callback])
        st.session_state.messages.append({"role":"assistant","content":response})
        st.write(response)