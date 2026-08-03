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


st.set_page_config(page_title="Langchain:Chat SQL")
st.title("Langchain:Chat SQL")


LOCALDB="USE_LOCALDB"
MYSQL="USE_SQL"

radio_opt = ["Use sqlite 3 database-student.db","connect to your SQL Database"]
selected_opt = st.sidebar.radio(label="Choose the DB which you want to chat",options=radio_opt)

if radio_opt.index(selected_opt)==1:
    db_uri = MYSQL
    mysql_host= st.sidebar.text_input("Provide MySQL host")
    mysql_user = st.sidebar.text_input("Provide MySQL user")
    mysql_pass = st.sidebar.text_input("password",type="password")
    mysql_db = st.sidebar.text_input("MySQL Database")
    
else:
    db_uri=LOCALDB
    
api_key = st.sidebar.text_input("Enter Geoq API key:",type="password")


if not db_uri:
    st.info("Please Enter database information")
    
if not api_key:
    st.info("Please provide groq api key")
    st.stop() 

###LLM model


    

llm = ChatGroq(model="llama-3.3-70b-versatile", groq_api_key=api_key, streaming=True)
"""llm = ChatNVIDIA(
    model="meta/llama-3.3-70b-instruct",
    api_key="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", 
    timeout=90,
    max_retries=3,
)"""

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