from langchain_core.prompts import ChatPromptTemplate
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain.chains import create_retrieval_chain
from langchain.chains import create_history_aware_retriever
from langchain_core.prompts import MessagesPlaceholder
from langchain_core.messages import AIMessage, HumanMessage
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
import random
from langchain_openai import ChatOpenAI
from langchain.chains import RetrievalQA
from langchain_openai import ChatOpenAI
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationalRetrievalChain
from langchain.prompts import PromptTemplate
import os
from pinecone import Pinecone
from langchain_pinecone import PineconeVectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import CharacterTextSplitter
from langchain.chains import create_retrieval_chain
from langchain_community.chat_message_histories import ChatMessageHistory
from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.runnables.history import RunnableWithMessageHistory
import sys
from env_vars import OPENAI_API_KEY, PINECONE_API_KEY , PINECONE_INDEX_NAME, GOOGLE_CSE_ID, GOOGLE_API_KEY
from .db_model import assistant_bot_history,db
import json
from .hoa_chatbot_prompts import new_hoa_prompt,community_name_wise_prompts, realestate_chatbot_prompt, realestate_market_insights_prompt, mortgage_solutions_bot_prompt, home_insurance_bot_prompt
from langchain_community.tools import DuckDuckGoSearchRun
import requests
from datetime import datetime
from typing import List, Dict, Optional
from operator import itemgetter
from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.runnables import Runnable, RunnableBranch, RunnablePassthrough, RunnableLambda, RunnableParallel
import logging
from functools import partial

logger = logging.getLogger(__name__)
openai_api_key = OPENAI_API_KEY

# configure client
pinecone_index_name = PINECONE_INDEX_NAME
pinecone_api_key = PINECONE_API_KEY
pc = Pinecone(api_key=pinecone_api_key)

# print(f"Openai {openai_api_key}")
# print(f"pinecone {pinecone_api_key}")


def serialize_chat_history(chat_history):
    return [{"type": msg.__class__.__name__, "data": msg.dict()} for msg in chat_history.messages]

def deserialize_chat_history(serialized_history):
    history = ChatMessageHistory()
    for msg in serialized_history:
        if msg["type"] == "HumanMessage":
            history.messages.append(HumanMessage(**msg["data"]))
        elif msg["type"] == "AIMessage":
            history.messages.append(AIMessage(**msg["data"]))
    return history

##First ever global chatbot function by tushar 

# def bot_question_answer_function(question,session_id):

    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
        # print(f"Index stats: {index_stats}")
    except Exception as e:
        print(f"Failed to describe Pinecone index stats: {e}")

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, input_key="query", output_key="result")
    random.seed(42)

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        # model_name="gpt-4o",
        # max_tokens=250,
        temperature=0.3,
    )
    contextualize_q_system_prompt = (
    "Given a chat history and the user question, "
    "formulate a standalone question which can be understood "
    "without the chat history. Do NOT answer the question, "
    "just reformulate it if needed and otherwise return it as is."
    )

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", new_hoa_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    store = {}

    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}
    # print(f"History#### {store}")

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    result = conversational_rag_chain.invoke(
        {"input": question},
        config={"configurable": {"session_id": session_id}},
    )["answer"]

    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result

##Second global chatbot function by Rushikesh
# def bot_question_answer_function(question, session_id):
    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Failed to describe Pinecone index stats: {e}")

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, input_key="query", output_key="result")
    random.seed(42)

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.3,
    )

    # Define the contextualize question prompt
    contextualize_q_system_prompt = (
        "Given a chat history and the user question, "
        "formulate a standalone question which can be understood "
        "without the chat history. Do NOT answer the question, "
        "just reformulate it if needed and otherwise return it as is."
    )

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", new_hoa_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    store = {}

    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Check if the question requires real-time or specific data
    real_time_keywords = ["current", "latest", "today", "recent", "now", "up-to-date"]
    requires_real_time_data = any(keyword in question.lower() for keyword in real_time_keywords)

    if requires_real_time_data:
        print("Real-time data requested. Skipping Pinecone and fetching from DuckDuckGo...")
        search_tool = DuckDuckGoSearchRun()
        search_results = search_tool.run(question)

        if search_results:
            final_prompt = f"Based on the following web search results, answer the question: {question}\n\nSearch Results:\n{search_results}"
            result = llm.invoke(final_prompt)
        else:
            result = "I couldn't find relevant information online."
    else:
        # Step 2: Use the RAG pipeline for non-real-time queries
        result = conversational_rag_chain.invoke(
            {"input": question},
            config={"configurable": {"session_id": session_id}},
        )["answer"]
        print("this is custom answer=========>", result)

        # Step 3: Fallback to DuckDuckGo if the RAG pipeline fails
        if not result or "I don't know" in result or "I'm not sure" in result:
            print("No relevant data found in Pinecone. Searching DuckDuckGo...")
            search_tool = DuckDuckGoSearchRun()
            search_results = search_tool.run(question)

            if search_results:
                final_prompt = f"Based on the following web search results, answer the question: {question}\n\nSearch Results:\n{search_results}"
                result = llm.invoke(final_prompt)
            else:
                result = "I couldn't find relevant information online."

    # Convert AIMessage to a serializable format
    if isinstance(result, AIMessage):
        result = result.content  # Extract the text content from the AIMessage object

    print("This is final response=============> ",result)
    print("This is type response=============> ",type(result))
    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    # Return the result in a JSON-serializable format
    return result

##Third test function for global chatbot by Rushikesh
# from duckduckgo_search import ddg
# from langchain.schema import AIMessage

# def search_web(query):
    """Function to search the web using DuckDuckGo."""
    try:
        # Fetch search results from DuckDuckGo
        search_results = DuckDuckGoSearchRun(query, max_results=3)  # Get top 3 results
        # Format the results
        results = []
        for item in search_results:
            results.append(f"{item['title']}: {item['link']}")
        return "\n".join(results)
    except Exception as e:
        print(f"Error searching DuckDuckGo: {e}")
        return None

# def bot_question_answer_function(question, session_id):
    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Failed to describe Pinecone index stats: {e}")

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, input_key="query", output_key="result")
    random.seed(42)

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.3,
    )

    # Define the contextualize question prompt
    contextualize_q_system_prompt = (
        "Given a chat history and the user question, "
        "formulate a standalone question which can be understood "
        "without the chat history. Do NOT answer the question, "
        "just reformulate it if needed and otherwise return it as is."
    )

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", new_hoa_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    store = {}

    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Use the RAG pipeline to check the vector database
    result = conversational_rag_chain.invoke(
        {"input": question},
        config={"configurable": {"session_id": session_id}},
    )["answer"]
    print("this is custom answer=========>", result)

    # Step 2: Fallback to DuckDuckGo if the RAG pipeline returns the hardcoded response
    if result == "[FETCH_FROM_DUCKDUCKGO]":
        print("No relevant data found in Pinecone. Searching DuckDuckGo...")
        search_results = search_web(question)

        if search_results:
            final_prompt = f"Based on the following web search results, answer the question: {question}\n\nSearch Results:\n{search_results}"
            result = llm.invoke(final_prompt)
        else:
            result = "I couldn't find relevant information online."

    # Convert AIMessage to a serializable format
    if isinstance(result, AIMessage):
        result = result.content  # Extract the text content from the AIMessage object

    print("This is final response=============> ", result)
    print("This is type response=============> ", type(result))

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    # Return the result in a JSON-serializable format
    return result

##duckduckgo first then custom knowledge then GPT knowledge then combine both and respond back approach
# def search_web_duckduckgo(query):
    """Function to search the web using DuckDuckGo."""
    try:
        # Fetch search results from DuckDuckGo
        search_tool = DuckDuckGoSearchRun()
        search_results = search_tool.run(query)
        return search_results
    except Exception as e:
        print(f"Error searching DuckDuckGo: {e}")
        return None

# def bot_question_answer_function(question, session_id):
    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Failed to describe Pinecone index stats: {e}")

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, input_key="query", output_key="result")
    random.seed(42)

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.3,
    )

    # Define the contextualize question prompt
    contextualize_q_system_prompt = (
        "Given a chat history and the user question, "
        "formulate a standalone question which can be understood "
        "without the chat history. Do NOT answer the question, "
        "just reformulate it if needed and otherwise return it as is."
    )

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", new_hoa_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    store = {}

    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Search DuckDuckGo for the latest information
    print("Searching DuckDuckGo for the latest information...")
    search_results = search_web_duckduckgo(question)
    print("DuckDuckGo search_results============>", search_results)

    # Step 2: Use the RAG pipeline to check the custom knowledge base and GPT's own knowledge
    print("Checking the custom knowledge base and GPT's own knowledge...")
    rag_response = conversational_rag_chain.invoke(
        {"input": question},
        config={"configurable": {"session_id": session_id}},
    )["answer"]
    print("this is custom answer=========>", rag_response)

    # Step 3: Combine the responses from DuckDuckGo and the RAG pipeline
    combined_information = f"""
    DuckDuckGo Search Results:
    {search_results}

    Custom Knowledge Base and GPT's Own Knowledge:
    {rag_response}
    """

    # Step 4: Rephrase the combined information into a single response
    final_prompt = f"""
    The following are the combined results for the query: "{question}"
    {combined_information}
    Based on this information, generate a detailed and polished response:
    """
    result = llm.invoke(final_prompt)

    # Convert AIMessage to a serializable format
    if isinstance(result, AIMessage):
        result = result.content  # Extract the text content from the AIMessage object

    print("This is final response=============> ", result)
    print("This is type response=============> ", type(result))

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    # Return the result in a JSON-serializable format
    return result




##Google Search first then custom knowledge then combine both and respond back approach
def search_web_google(query):
    """Function to search the web using Google Custom Search API with error handling."""
    logger.info(f"Performing Google search for query: '{query}'")
    try:
        url = f"https://www.googleapis.com/customsearch/v1?q={query}&key={GOOGLE_API_KEY}&cx={GOOGLE_CSE_ID}"
        response = requests.get(url, timeout=5)
        response.raise_for_status()
        results = response.json()
        
        search_results = ""
        if "items" in results:
            for item in results.get("items", [])[:3]:
                title = item.get('title', 'No Title')
                link = item.get('link', '#')
                snippet = item.get('snippet', 'No snippet available.')
                search_results += f"Title: {title}\nLink: {link}\nSnippet: {snippet}\n\n"
        
        return search_results if search_results else "No relevant search results found on Google."
    except requests.exceptions.RequestException as e:
        logger.error(f"Error calling Google Custom Search API: {e}", exc_info=True)
        return "Could not perform a web search due to a network issue."
    except Exception as e:
        logger.error(f"An unexpected error occurred during Google search: {e}", exc_info=True)
        return "An unexpected error occurred while searching the web."
# def bot_question_answer_function(question, session_id):
    """Handles question-answering using Google Search + RAG + GPT-4o-mini"""
    
    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Failed to describe Pinecone index stats: {e}")

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True, input_key="query", output_key="result")
    random.seed(42)

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.3,
    )

    # Contextualize question
    contextualize_q_system_prompt = (
        "Given a chat history and the user question, "
        "formulate a standalone question which can be understood "
        "without the chat history. Do NOT answer the question, "
        "just reformulate it if needed and otherwise return it as is."
    )

    contextualize_q_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", contextualize_q_system_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_q_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
        [
            ("system", new_hoa_prompt),
            MessagesPlaceholder("chat_history"),
            ("human", "{input}"),
        ]
    )

    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    store = {}

    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Search Google Custom Search API for the latest information
    print("Searching Google for the latest information...")
    search_results = search_web_google(question)
    print("Google search_results================>", search_results)

    # Step 2: Use the RAG pipeline to check the custom knowledge base and GPT's own knowledge
    print("Checking the custom knowledge base and GPT's own knowledge...")
    rag_response = conversational_rag_chain.invoke(
        {"input": question},
        config={"configurable": {"session_id": session_id}},
    )["answer"]
    print("Rag_response================>", rag_response)


    # Step 3: Combine the responses from Google Search and the RAG pipeline
    combined_information = f"""
    Google Search Results:
    {search_results}

    Custom Knowledge Base and GPT's Own Knowledge:
    {rag_response}
    """
    print("Google combined_information================>", combined_information)
    # Step 4: Generate a final polished response
    final_prompt = f"""
    The following are the combined results for the query: "{question}"
    {combined_information}
    Based on this information, generate a detailed and polished response:
    """
    print("final_prompt===============>", final_prompt)
    result = llm.invoke(final_prompt)
    print("result===============>", result)


    # Convert AIMessage to a serializable format
    if isinstance(result, AIMessage):
        result = result.content  # Extract the text content from the AIMessage object

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result

def log_and_pass_through(input_data, key_to_log, message):
    """A generic helper to print a specific key from the input dict."""
    print(f"\n====[DEBUG] {message}====")
    print(input_data[key_to_log])
    print("==============================\n")
    return input_data # IMPORTANT: Always return the input to continue the chain

def log_summary_docs(chain_input):
    """Logs the content of 'summary_docs'."""
    return log_and_pass_through(chain_input, "summary_docs", "Summary Docs Retrieved")

def log_detail_docs(chain_input):
    """Logs the content of 'detail_docs'."""
    return log_and_pass_through(chain_input, "detail_docs", "Detail Docs Retrieved")

def answer_from_summary(chain_input):
    """Logs that the answer is from the summary and formats the output."""
    print("\n>>> [DECISION] Answering from SUFFICIENT summary context. No detail lookup needed.\n")
    # The original branch returned this dictionary, so we do the same
    return {"answer": chain_input["summary_answer"]}

def answer_from_details(chain_input):
    """Logs that the answer is from the details and passes through the final answer."""
    # This function receives the output from the fallback_chain, which is already {"answer": ...}
    print("\n>>> [DECISION] Summary was insufficient. Answering from FALLBACK to detailed context.\n")
    # We just need to pass the answer through
    return chain_input


class ChatbotDependencies:
    """Holds all shared, expensive-to-create objects for the chatbot."""
    def __init__(self, index_name=pinecone_index_name):
        logger.info("Initializing Chatbot Dependencies...")
        try:
            pc.Index(index_name).describe_index_stats()
            self.llm = ChatOpenAI(model_name="gpt-4o", temperature=0.1, openai_api_key=OPENAI_API_KEY)
            self.embeddings = OpenAIEmbeddings(openai_api_key=OPENAI_API_KEY)
            self.summary_vectorstore = PineconeVectorStore(
                index_name=index_name, embedding=self.embeddings, text_key='community_rules'
            )
            self.detail_vectorstore = PineconeVectorStore(
                index_name=index_name, embedding=self.embeddings, text_key='text'
            )
            logger.info("Chatbot dependencies initialized successfully.")
        except Exception as e:
            logger.error(f"Failed to initialize chatbot dependencies for index '{index_name}'", exc_info=True)
            raise ConnectionError("Failed to connect to backend services.") from e

def get_session_history(session_id: str, cache: dict) -> BaseChatMessageHistory:
    """Loads chat history from a request-local cache first, then falls back to the DB."""
    if session_id in cache:
        logger.info(f"Local cache hit for session '{session_id}'.")
        return cache[session_id]

    logger.info(f"Local cache miss for session '{session_id}'. Querying database.")
    try:
        db_record = assistant_bot_history.query.filter_by(session_id=session_id).first()
        if db_record and db_record.history:
            history_json = json.loads(db_record.history)
            history = deserialize_chat_history(history_json)
        else:
            history = ChatMessageHistory()
    except Exception as e:
        logger.error(f"Failed to load/deserialize history for '{session_id}' from DB. Using empty history.", exc_info=True)
        history = ChatMessageHistory()
    
    cache[session_id] = history
    return history

def save_session_history(session_id: str, history: BaseChatMessageHistory):
    """Saves the updated chat history to the database (UPSERT)."""
    try:
        history_json = json.dumps(serialize_chat_history(history))
        existing_record = assistant_bot_history.query.filter_by(session_id=session_id).first()
        if existing_record:
            existing_record.history = history_json
        else:
            new_record = assistant_bot_history(session_id=session_id, history=history_json)
            db.session.add(new_record)
        db.session.commit()
        logger.info(f"Successfully saved history to DB for session '{session_id}'.")
    except Exception as e:
        logger.error(f"CRITICAL: Failed to save history to DB for session '{session_id}'.", exc_info=True)
        db.session.rollback()


def create_community_specific_chain(dependencies: ChatbotDependencies, community_name: str) -> Runnable:
    """Builds the RAG chain for the community-specific bot."""

    llm_greeting_checker_prompt = ChatPromptTemplate.from_template(
        """You are a text analysis model. Your sole job is to determine if a user's message is a simple social greeting or if it contains an actual question or request.

        - If the message is purely a greeting (e.g., "hi", "good morning", "how's it going?"), respond with the single word: YES
        - If the message contains a question, command, or any request for information (e.g., "hello, what are the rules?", "I have a problem"), respond with the single word: NO

        User's message: "{input}"

        Respond with ONLY 'YES' or 'NO'.
        """
    )
    llm_greeting_checker_chain = llm_greeting_checker_prompt | dependencies.llm | StrOutputParser()

    def is_greeting_llm(input_dict: dict) -> bool:
        """Condition: Invokes an LLM to check if the input is purely a social greeting."""
        llm_response = llm_greeting_checker_chain.invoke(input_dict)
        logger.info(f"LLM Greeting Check for '{input_dict['input']}': Result is '{llm_response}'")
        return llm_response.strip().upper() == "YES"


    llm_community_checker_prompt = ChatPromptTemplate.from_template(
        """You are a highly efficient text analysis model. Your sole task is to determine if the user's question pertains to the community of focus.

        The current community of focus is: "{community_name}"
        The user's question is: "{input}"

        Analyze the user's question.
        - If the question is about the "{community_name}" community or is a generic question (implicitly about the current community), respond with the single word: YES
        - If the question is explicitly about a DIFFERENT community, respond with the single word: NO

        Respond with ONLY 'YES' or 'NO'.
        """
    )
    llm_community_checker_chain = llm_community_checker_prompt | dependencies.llm | StrOutputParser()

    def is_about_different_community_llm(input_dict: dict) -> bool:
        """Condition: Invokes an LLM to check if the user is asking about a different community."""
        llm_response = llm_community_checker_chain.invoke(input_dict)
        logger.info(f"LLM Community Check for '{input_dict['input']}': Result is '{llm_response}'")
        return llm_response.strip().upper() == "NO"

    dynamic_greet_action = (
        ChatPromptTemplate.from_template(
            "You are 'Oscar-AI', a friendly and professional HOA community assistant. A user has just sent a greeting. Generate a brief, welcoming response."
        )
        | dependencies.llm
        | StrOutputParser()
        | (lambda response_str: {"answer": response_str})
    )

    dynamic_different_community_action = (
        ChatPromptTemplate.from_template(
            """You are 'Oscar-AI', a helpful assistant for the "{community_name}" Community. The user asked: "{input}". This question seems to be about a different community. Politely clarify that you only have information for the "{community_name}" Community and suggest they refer to the other community's official resources."""
        )
        | dependencies.llm
        | StrOutputParser()
        | (lambda response_str: {"answer": response_str})
    )

    community_name_lower = community_name.lower()
    summary_retriever = dependencies.summary_vectorstore.as_retriever(
        search_kwargs={"filter": {"community_name": {"$eq": community_name_lower}, "community_overview": {"$exists": True}}, "k": 1}
    )
    detail_retriever = dependencies.detail_vectorstore.as_retriever(
        search_kwargs={"filter": {"community_name": {"$eq": community_name_lower}, "community_overview": {"$exists": False}}, "k": 4}
    )
    
    summary_answer_prompt = ChatPromptTemplate.from_template(
        """You are a Triage Agent for a RAG (Retrieval-Augmented Generation) chatbot. Your sole task is to decide if the provided "Context" is sufficient to give a complete and factual answer to the "User's Question".

        ### Your Task:
        Rigorously search the ENTIRE "Context" provided below (both the "Community Overview" and "Community Rules" sections) for a direct answer to the "User's Question".

        ### Your Decision Logic:
        - **IF** you find a specific, factual statement that fully and directly answers the question, then you MUST provide that direct answer and nothing more. This is a **Sufficient Answer**.
        - **ELSE** (if the context is empty, irrelevant, or only provides a vague, high-level hint that doesn't fully satisfy the user's query), then the context is **Insufficient**. In this case, your ONLY response MUST be the exact phrase: `FALLBACK_TO_DETAIL`

        ---
        ### Examples of Your Logic:

        **Example 1 (Sufficient Answer from Rules):**
        User's Question: Is there a swimming pool?
        Context:
        Community Rules:
        - Swimming Pool Rules: Swimming pool is not available in this community.
        Your Response: Swimming pool is not available in this community.

        **Example 2 (Sufficient Answer from Overview):**
        User's Question: How many homes are in this community?
        Context:
        Community Overview:
        Glenwood is home to 396 homeowners who enjoy a close-knit community atmosphere.
        Your Response: Glenwood is home to 396 homeowners.

        **Example 3 (Insufficient Hint):**
        User's Question: What are the specific parking rules for guests?
        Context:
        Community Rules:
        - Parking and Vehicle Rules: Parking is typically restricted to designated areas.
        Your Response: FALLBACK_TO_DETAIL
        ---

        Now, perform your task based on the real context and question below.

        Context:
        {context}

        User's Question:
        {question}
        """
    )
    
    summary_answer_chain = summary_answer_prompt | dependencies.llm | StrOutputParser()

    qa_prompt = ChatPromptTemplate.from_messages([
        ("system", community_name_wise_prompts), 
        MessagesPlaceholder("chat_history"), 
        ("human", "{input}")
    ])
    question_answer_chain = create_stuff_documents_chain(dependencies.llm, qa_prompt)

    fallback_chain = (
        RunnableParallel({
            "context": itemgetter("detail_docs"),
            "input": itemgetter("question"),
            "chat_history": itemgetter("chat_history"),
            "community_name": itemgetter("community_name")
        })
        | question_answer_chain
        | (lambda ans: {"answer": ans})
        | RunnableLambda(answer_from_details)
    )

    prepare_and_summarize_chain = RunnablePassthrough.assign(
        summary_docs=itemgetter("question") | summary_retriever
    ).pipe(log_summary_docs).assign(
        summary_answer=RunnableParallel({
            "context": lambda x: format_docs_for_llm(x["summary_docs"]),
            "question": itemgetter("question")
        }) | summary_answer_chain
    )

    conditional_chain = RunnableBranch(
        (lambda x: "FALLBACK_TO_DETAIL" in x["summary_answer"], fallback_chain),
        RunnableLambda(answer_from_summary) 
    )
    
    contextualize_q_prompt = ChatPromptTemplate.from_messages([
        ("system", "Given a chat history and the latest user question, formulate a standalone question which can be understood without the chat history. Do NOT answer the question, just reformulate it if needed and otherwise return it as is."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
    ])
    rephrase_question_chain = contextualize_q_prompt | dependencies.llm | StrOutputParser()
    
    main_rag_chain = (
        RunnablePassthrough.assign(
            question=rephrase_question_chain,
            chat_history=itemgetter("chat_history"),
            community_name=itemgetter("community_name")
        )
        | prepare_and_summarize_chain
        | RunnablePassthrough.assign(
            detail_docs=itemgetter("question") | detail_retriever,
        ).pipe(log_detail_docs)
        | conditional_chain
    )
    
    final_chain_with_early_exits = RunnableBranch(
        (is_greeting_llm, dynamic_greet_action),
        (is_about_different_community_llm, dynamic_different_community_action),
        main_rag_chain
    )

    return final_chain_with_early_exits



def create_general_bot_chain(dependencies: ChatbotDependencies) -> Runnable:
    """Builds the RAG chain for the general-purpose, prioritized bot."""
    retriever_priority1 = dependencies.summary_vectorstore.as_retriever(
        search_kwargs={'filter': {"$and": [{"community_overview": {"$exists": True}}, {"community_rules": {"$exists": True}}]}}
    )
    retriever_priority2 = dependencies.detail_vectorstore.as_retriever(
        search_kwargs={'filter': {"$and": [{"community_overview": {"$exists": False}}]}}
    )

    CANNOT_ANSWER_STRING = "CANNOT_ANSWER_FROM_CONTEXT"
    checker_prompt = ChatPromptTemplate.from_template(f"""
        Based ONLY on the provided context, can you answer the user's question?
        Context: {{context}}
        Question: {{question}}
        If yes, provide a direct answer. If no, respond with ONLY the text: {CANNOT_ANSWER_STRING}
    """)
    checker_chain = checker_prompt | dependencies.llm | StrOutputParser()
    
    def prioritized_retrieval_logic(inputs: dict) -> dict:
        standalone_question = inputs['standalone_question']
        logger.info(f"Running prioritized retrieval for: '{standalone_question}'")

        logger.info("Attempting retrieval from Priority 1 Docs (Structured)...")
        docs_p1 = retriever_priority1.invoke(standalone_question)
        if docs_p1:
            context_p1 = format_docs_for_llm(docs_p1)
            if context_p1:
                response = checker_chain.invoke({"context": context_p1, "question": standalone_question})
                if CANNOT_ANSWER_STRING not in response:
                    logger.info("SUCCESS: Answer found in Priority 1 docs.")
                    return {"source": "Internal Knowledge Base (Structured)", "answer_context": response}
            
        logger.info("Attempting retrieval from Priority 2 Docs (General)...")
        docs_p2 = retriever_priority2.invoke(standalone_question)
        if docs_p2:
            context_p2 = "\n---\n".join([doc.page_content for doc in docs_p2 if doc.page_content])
            if context_p2:
                response = checker_chain.invoke({"context": context_p2, "question": standalone_question})
                if CANNOT_ANSWER_STRING not in response:
                    logger.info("SUCCESS: Answer found in Priority 2 docs.")
                    return {"source": "Internal Knowledge Base (General)", "answer_context": response}

        logger.warning("No answer found in internal knowledge base. Falling back to Google Search.")
        google_results = search_web_google(standalone_question)
        if "No relevant search results" not in google_results and "Could not perform" not in google_results:
            logger.info("SUCCESS: Found results from Google Search.")
            return {"source": "Google Search", "answer_context": google_results}

        logger.error("FAILURE: No information found in any source.")
        return {"source": "None", "answer_context": "I'm sorry, but after checking all available resources, I couldn't find any information to answer your question."}

    standalone_question_chain = ChatPromptTemplate.from_messages([
        ("system", "Given a chat history and the latest user question, formulate a standalone question which can be understood without the chat history. Do NOT answer the question, just reformulate it if needed and otherwise return it as is."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
    ]) | dependencies.llm | StrOutputParser()
    
    final_synthesis_prompt = ChatPromptTemplate.from_messages([
        ("system", new_hoa_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
    ])
    
    return (
        RunnablePassthrough.assign(
            standalone_question=standalone_question_chain
        )
        | RunnablePassthrough.assign(
            retrieval_results=RunnableLambda(prioritized_retrieval_logic)
        )
        | RunnablePassthrough.assign(
            context=lambda x: f"Source of Information: {x['retrieval_results']['source']}\n\nRetrieved Information:\n{x['retrieval_results']['answer_context']}"
        )
        | {
            "input": itemgetter("input"),
            "chat_history": itemgetter("chat_history"),
            "context": itemgetter("context")
          }
        | final_synthesis_prompt 
        | dependencies.llm
    )

def run_conversational_chain(
    rag_chain: Runnable,
    session_id: str,
    initial_input: Dict,
    output_key: str = "content"
) -> str:
    """Wraps any RAG chain with history, invokes it, saves history, and returns the response."""
    request_local_cache = {}
    history_getter = partial(get_session_history, cache=request_local_cache)

    conversational_chain = RunnableWithMessageHistory(
        rag_chain, history_getter,
        input_messages_key="input", history_messages_key="chat_history",
        output_messages_key="answer" if output_key != "content" else None 
    )

    logger.info(f"Invoking RAG chain for session '{session_id}'...")
    result_payload = conversational_chain.invoke(initial_input, config={"configurable": {"session_id": session_id}})
    
    if output_key == "content":
        final_response = result_payload.content if hasattr(result_payload, 'content') else str(result_payload)
    else:
        final_response = result_payload.get(output_key, "I'm sorry, I was unable to generate a response.")

    logger.info(f"Final Response for session '{session_id}': '{final_response[:200]}...'")

    updated_history = request_local_cache.get(session_id)
    if updated_history:
        save_session_history(session_id, updated_history)
    else:
        logger.warning(f"Could not find updated history in local cache for session {session_id} to save.")

    return final_response


def chatbot_question_answer_function(question: str, session_id: str, community_name: Optional[str] = None) -> str:
    """A unified chatbot function that intelligently dispatches to the correct RAG chain."""
    if not question or not isinstance(question, str):
        logger.warning("Received an empty or invalid question.")
        return "Please provide a valid question."
    if not session_id or not isinstance(session_id, str):
        logger.error("Received a request without a valid session_id.")
        return "A valid session ID is required to use the chat service."

    try:
        dependencies = ChatbotDependencies()
        rag_chain = None

        if community_name:
            logger.info(f"Dispatching to COMMUNITY-SPECIFIC chain | Community: '{community_name}' | Session: '{session_id}'")
            rag_chain = create_community_specific_chain(dependencies, community_name)
            initial_input = {"input": question, "community_name": community_name}
            output_key = "answer"
        else:
            logger.info(f"Dispatching to GENERAL bot chain | Session: '{session_id}'")
            rag_chain = create_general_bot_chain(dependencies)
            initial_input = {"input": question}
            output_key = "content"
        
        if not rag_chain:
             logger.critical("RAG chain was not created for the request. This indicates a logic error.")
             raise ValueError("Chain creation failed.")

        return run_conversational_chain(
            rag_chain=rag_chain,
            session_id=session_id,
            initial_input=initial_input,
            output_key=output_key
        )
    except ConnectionError as e:
        logger.error(f"A connection error occurred for session '{session_id}': {e}", exc_info=True)
        return "I'm sorry, I'm having trouble connecting to my knowledge base at the moment. Please try again later."
    except Exception as e:
        logger.error(f"An unexpected top-level error occurred for session '{session_id}'.", exc_info=True)
        return "I'm sorry, but I've encountered an unexpected technical issue. Please try your request again."




##function for realestate Q&A bot
def realestate_chatbot(question, session_id):
    """Handles real estate Q&A using Google Search + RAG (removing GPT's own knowledge)."""

    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Pinecone Connection Error: {e}")
        return "Error connecting to the knowledge base."

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True,
        input_key="query",
        output_key="result"
    )

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.1
    )

    # Define prompts
    contextualize_prompt = ChatPromptTemplate.from_messages([
        ("system", "Reformulate the question to be standalone. Do NOT answer it."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", realestate_chatbot_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
        ("system", "Here is some additional information to assist you:\n\n{context}"),
    ]
    )



    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    # Load session history
    store = {}
    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Google Search
    print("Searching Google for relevant information...")
    search_results = search_web_google(question)
    print("Google Search Results:", search_results)

    # Step 2: Retrieve from Pinecone
    retrieved_docs = retriever.invoke(question)
    print("Retrieved from Pinecone:", [doc.page_content for doc in retrieved_docs])

    # Step 3: Run through RAG pipeline
    print("Querying the custom knowledge base...")
    rag_response = conversational_rag_chain.invoke(
    {"input": question, "context": retrieved_docs},
    config={"configurable": {"session_id": session_id}},
    )["answer"]

    print("RAG Response:", rag_response)

    # Step 4: Generate final response
    combined_information = f"""
    Google Search Results:
    {search_results}

    Custom Knowledge Base:
    {rag_response}
    """
    print("Combined Information:", combined_information)

    final_prompt = f"""
    You are an intelligent assistant that only answers questions related to **real estate, community management, and HOA services**.  
    Strictly **ignore** any questions outside these domains.  

    **User Query:**  
    "{question}"

    **Instructions:**  
    - If the question is related to **real estate, property locations, HOA rules, or community management**, generate a concise, factual answer using the retrieved data.  
    - If the question is **not** related to real estate, respond with:  
    *"I'm here to assist with real estate and community-related inquiries. Let me know if you have questions about properties, communities, or HOA services!"*  

    **Sources of information:**  
    {combined_information}

    Now, generate the appropriate response based on the question.
    """


    print("Final Prompt for GPT:", final_prompt)
    result = llm.invoke(final_prompt)

    if hasattr(result, "content"):
        result = result.content  

    print("Final Response:", result)

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result




##function for market insights Q&A bot
def market_insights_chatbot(question, session_id):
    """Handles real estate Q&A using Google Search + RAG (removing GPT's own knowledge)."""

    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Pinecone Connection Error: {e}")
        return "Error connecting to the knowledge base."

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True,
        input_key="query",
        output_key="result"
    )

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.1
    )

    # Define prompts
    contextualize_prompt = ChatPromptTemplate.from_messages([
        ("system", "Reformulate the question to be standalone. Do NOT answer it."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", realestate_market_insights_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
        ("system", "Here is some additional information to assist you:\n\n{context}"),
    ]
    )



    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    # Load session history
    store = {}
    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Google Search
    print("Searching Google for relevant information...")
    search_results = search_web_google(question)
    print("Google Search Results:", search_results)

    # Step 2: Retrieve from Pinecone
    retrieved_docs = retriever.invoke(question)
    print("Retrieved from Pinecone:", [doc.page_content for doc in retrieved_docs])

    # Step 3: Run through RAG pipeline
    print("Querying the custom knowledge base...")
    rag_response = conversational_rag_chain.invoke(
    {"input": question, "context": retrieved_docs},
    config={"configurable": {"session_id": session_id}},
    )["answer"]

    print("RAG Response:", rag_response)

    # Step 4: Generate final response
    combined_information = f"""
    Google Search Results:
    {search_results}

    Custom Knowledge Base:
    {rag_response}
    """
    print("Combined Information:", combined_information)

    final_prompt = f"""
        You are an intelligent assistant specializing in **real estate market insights**.  
        Strictly **ignore** non-real-estate questions.  

        **User Query:**  
        "{question}"

        **Instructions:**  
        - Your primary source of information is the **latest data from Google Search**.  
        - If relevant data is available from Google, prioritize that in your response.  
        - Supplement your answer with Pinecone knowledge **only if Google results are missing or incomplete**.  
        - If no real estate-related data is available, say:  
          - Reply- **"I couldn't find the latest insights on this topic. Would you like me to refine my search?"**  
        - If the question is relevant to market insights, generate the best response based on the retrieved information.  
        - Otherwise, reply: **"I can only answer real estate market insights-related questions."**  


        **Latest Market Data from Google:**  
        {search_results}

        **Additional Knowledge Base Insights (if needed):**  
        {rag_response}

        Now, generate the most up-to-date response based on this information.
        """


    print("Final Prompt for GPT:", final_prompt)
    result = llm.invoke(final_prompt)

    if hasattr(result, "content"):
        result = result.content  

    print("Final Response:", result)

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result



##function for mortgage solutions Q&A bot
def mortgage_solutions_chatbot(question, session_id):
    """Handles real estate Q&A using Google Search + RAG (removing GPT's own knowledge)."""

    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Pinecone Connection Error: {e}")
        return "Error connecting to the knowledge base."

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True,
        input_key="query",
        output_key="result"
    )

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.1
    )

    # Define prompts
    contextualize_prompt = ChatPromptTemplate.from_messages([
        ("system", "Reformulate the question to be standalone. Do NOT answer it."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", mortgage_solutions_bot_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
        ("system", "Here is some additional information to assist you:\n\n{context}"),
    ]
    )



    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    # Load session history
    store = {}
    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Google Search
    print("Searching Google for relevant information...")
    search_results = search_web_google(question)
    print("Google Search Results:", search_results)

    # Step 2: Retrieve from Pinecone
    retrieved_docs = retriever.invoke(question)
    print("Retrieved from Pinecone:", [doc.page_content for doc in retrieved_docs])

    # Step 3: Run through RAG pipeline
    print("Querying the custom knowledge base...")
    rag_response = conversational_rag_chain.invoke(
    {"input": question, "context": retrieved_docs},
    config={"configurable": {"session_id": session_id}},
    )["answer"]

    print("RAG Response:", rag_response)

    # Step 4: Generate final response
    combined_information = f"""
    Google Search Results:
    {search_results}

    Custom Knowledge Base:
    {rag_response}
    """
    print("Combined Information:", combined_information)

    final_prompt = f"""
        You are an intelligent assistant specializing in **mortgage solutions and home financing guidance**.  
        Strictly **ignore** non-mortgage-related questions.  

        **User Query:**  
        "{question}"

        **Response Strategy:**  
        - **Primary Source:** Use the **latest mortgage rates, loan options, and financing insights** from **Google Search**.  
        - **Supplementary Source:** If **Google results are missing or incomplete**, use **Pinecone knowledge** to enhance the response.  
        - If no mortgage-related data is available, say:  
          - Reply:  **"I couldn't find the latest insights on this topic. Would you please elaborate your question else if it is not about the mortgage/home financing related then I won't be able to answer it!"**     
        - **If the Query is Outside Mortgage Solutions:**  
          - Reply: **"I can only provide insights related to mortgage solutions and home financing."**  

        **Latest Mortgage Data from Google:**  
        {search_results}

        **Additional Knowledge Base Insights (if needed):**  
        {rag_response}

        Now, generate the most accurate and up-to-date response based on this information.
        """



    print("Final Prompt for GPT:", final_prompt)
    result = llm.invoke(final_prompt)

    if hasattr(result, "content"):
        result = result.content  

    print("Final Response:", result)

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result


##Home Insurance bot
def home_insurance_chatbot(question, session_id):
    """Handles home insurance Q&A using Google Search + RAG (removing GPT's own knowledge)."""

    # Connect to Pinecone index
    try:
        print("Connecting to Pinecone index...")
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index_stats = index.describe_index_stats()
    except Exception as e:
        print(f"Pinecone Connection Error: {e}")
        return "Error connecting to the knowledge base."

    embeddings = OpenAIEmbeddings()
    vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)
    retriever = vectorstore.as_retriever()

    memory = ConversationBufferMemory(
        memory_key="chat_history",
        return_messages=True,
        input_key="query",
        output_key="result"
    )

    llm = ChatOpenAI(
        openai_api_key=openai_api_key,
        model_name="gpt-4o-mini",
        temperature=0.1
    )

    # Define prompts
    contextualize_prompt = ChatPromptTemplate.from_messages([
        ("system", "Reformulate the question to be standalone. Do NOT answer it."),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}")
    ])

    history_aware_retriever = create_history_aware_retriever(
        llm, retriever, contextualize_prompt
    )

    qa_prompt = ChatPromptTemplate.from_messages(
    [
        ("system", home_insurance_bot_prompt),
        MessagesPlaceholder("chat_history"),
        ("human", "{input}"),
        ("system", "Here is some additional information to assist you:\n\n{context}"),
    ]
    )



    question_answer_chain = create_stuff_documents_chain(llm, qa_prompt)
    rag_chain = create_retrieval_chain(history_aware_retriever, question_answer_chain)

    # Load session history
    store = {}
    get_history = assistant_bot_history.query.filter_by(session_id=session_id).all()
    for i in get_history:
        try:
            serialized_store = json.loads(i.history)
            store = {k: deserialize_chat_history(v) for k, v in serialized_store.items()}
        except json.JSONDecodeError:
            store = {}

    def get_session_history(session_id) -> BaseChatMessageHistory:
        session_id = str(session_id)
        if session_id not in store:
            store[session_id] = ChatMessageHistory()
        return store[session_id]

    conversational_rag_chain = RunnableWithMessageHistory(
        rag_chain,
        get_session_history,
        input_messages_key="input",
        history_messages="history",
        history_messages_key="chat_history",
        output_messages_key="answer",
    )

    # Step 1: Google Search
    print("Searching Google for relevant information...")
    search_results = search_web_google(question)
    print("Google Search Results:", search_results)

    # Step 2: Retrieve from Pinecone
    retrieved_docs = retriever.invoke(question)
    print("Retrieved from Pinecone:", [doc.page_content for doc in retrieved_docs])

    # Step 3: Run through RAG pipeline
    print("Querying the custom knowledge base...")
    rag_response = conversational_rag_chain.invoke(
    {"input": question, "context": retrieved_docs},
    config={"configurable": {"session_id": session_id}},
    )["answer"]

    print("RAG Response:", rag_response)

    # Step 4: Generate final response
    combined_information = f"""
    Google Search Results:
    {search_results}

    Custom Knowledge Base:
    {rag_response}
    """
    print("Combined Information:", combined_information)

    final_prompt = f"""
        You are an intelligent assistant specializing in **home insurance policies and coverage guidance**.  
        Strictly **ignore** non-insurance-related questions.  

        **User Query:**  
        "{question}"

        **Response Strategy:**  
        - Your primary source of information is the **latest data from Google Search**.  
        - If relevant data is available from Google, prioritize that in your response.  
        - Supplement your answer with Pinecone knowledge **only if Google results are missing or incomplete**.
        - If no home insurance related data is available, say:  
        *"I couldn't find the latest insights on this topic. Would you please elaborate your question else if the question is not related to home insurance related topic I won't be able to answer it!?"*  
        - **If the Query is Outside Home Insurance Topics:**  
          - Reply: **"I can only provide insights related to home insurance policies and coverage."**  

        **Latest Insurance Data from Google:**  
        {search_results}

        **Additional Knowledge Base Insights (if needed):**  
        {rag_response}

        Now, generate the most accurate and up-to-date response based on this information.
        """  



    print("Final Prompt for GPT:", final_prompt)
    result = llm.invoke(final_prompt)

    if hasattr(result, "content"):
        result = result.content  

    print("Final Response:", result)

    # Store updated chat history
    serialized_store = {k: serialize_chat_history(v) for k, v in store.items()}
    history_store = assistant_bot_history(session_id=session_id, history=json.dumps(serialized_store))
    db.session.add(history_store)
    db.session.commit()

    return result

def latest_date_filter(index, community_name):

    query_filter = {"community_name": community_name}

    community_vectors = index.query(
        vector=[0.0]*1536,  # dummy vector, we only want metadata
        top_k=1000,
        include_metadata=True,
        filter=query_filter
    )["matches"]

    latest_date = None
    with open('vector_community', 'w') as f:
        f.write(str(community_vectors))

    for match in community_vectors:
        metadata = match.get("metadata", {})
        version_str = metadata.get("version_date", "")
        try:
            version_dt = datetime.strptime(version_str, "%Y-%m-%d")
            if latest_date is None or version_dt > latest_date:
                latest_date = version_dt

        except Exception:
            continue  # Skip invalid dates

    if latest_date:
        version_filter = {
            "community_name": community_name,
            "version_date": latest_date.strftime("%Y-%m-%d")
        }
    else:
        version_filter = {"community_name": community_name}

    return version_filter



def format_docs_for_llm(docs):
    if not docs:
        return ""
    formatted_docs = []
    for doc in docs:
        metadata = doc.metadata
        overview = metadata.get('community_overview', 'No overview available.')
        # rules_str = metadata.get('community_rules', '{}')
        rules_str = doc.page_content

        try:
            rules_dict = json.loads(rules_str)
            if rules_dict:
                rules_list = "\n".join([f"- {key}: {value}" for key, value in rules_dict.items()])
                rules_formatted = f"**Community Rules:**\n{rules_list}"
            else:
                rules_formatted = "**Community Rules:** Not specified."
        except (json.JSONDecodeError, TypeError):
            rules_formatted = f"**Community Rules:**\n{rules_str}"

        community_name = metadata.get('community_name', 'This Community')

        content = (
            f"Information for {community_name}\n"
            f"{rules_formatted}\n\n"
            f"**Community Overview:**\n{overview}"
        )
        formatted_docs.append(content)
        
    return "\n\n".join(formatted_docs)