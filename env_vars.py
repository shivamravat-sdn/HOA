from dotenv import load_dotenv
import os

# Load environment variables from the .env file
load_dotenv()

# Fetch the API key
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
DEV_MYSQL_ROOT = os.getenv("DEV_MYSQL_ROOT")
SECRET_KEY = os.getenv("SECRET_KEY")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
GOOGLE_PLACES_API_KEY = os.getenv("GOOGLE_PLACES_API_KEY")
GOOGLE_CSE_ID = os.getenv("GOOGLE_CSE_ID")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
RULES_DOC_PATH = os.getenv("RULES_DOC_PATH")
TESSDATA_PREFIX = os.getenv("TESSDATA_PREFIX")
PINECONE_INDEX_NAME = os.getenv("PINECONE_INDEX_NAME")

DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")

AWS_STORAGE_BUCKET_NAME = os.getenv("AWS_STORAGE_BUCKET_NAME")


# Raise an error if the key is not found
if not OPENAI_API_KEY:
    raise ValueError("OPENAI_API_KEY not found. Check your .env file.")
