from langchain_pinecone import PineconeVectorStore
from langchain_openai import OpenAIEmbeddings
from langchain_community.document_loaders import TextLoader
from langchain_text_splitters import CharacterTextSplitter
# from langchain.vectorstores.pinecone import Pinecone
from langchain_community.vectorstores import Pinecone
# import pandas as pd
import os
import pinecone
import openai
import sys
from env_vars import OPENAI_API_KEY, PINECONE_API_KEY, PINECONE_INDEX_NAME
# configure client
pinecone_api_key = PINECONE_API_KEY
pc = Pinecone(api_key=pinecone_api_key)

pinecone_index_name = PINECONE_INDEX_NAME
index_name= pinecone_index_name
index = pc.Index(index_name)
index.describe_index_stats()
openai_api_key = OPENAI_API_KEY
embeddings = OpenAIEmbeddings()
vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)

def vector_embedding_fun(texts_file_path):
    try:
        # path to an example text file
        loader = TextLoader(texts_file_path)
        documents = loader.load()
    except Exception as e:
        return f"Failed to load documents: {e}"

    try:
        text_splitter = CharacterTextSplitter(chunk_size=3000, chunk_overlap=600)
        docs = text_splitter.split_documents(documents)

        # skip the pinecone connection step
        index_name = pinecone_index_name
        index = pc.Index(index_name)
        index.describe_index_stats()

        embeddings = OpenAIEmbeddings()
        # vectorstore = PineconeVectorStore(index_name=index_name, embedding=embeddings)

        vectorstore_from_docs = PineconeVectorStore.from_documents(
            documents,
            index_name=index_name,
            embedding=embeddings
        )

        return "Successfully created"
    except Exception as e:
        return f"Failed to create vector embeddings: {e}"