import os
import json
import logging
import psycopg2
from psycopg2 import sql
import time
import tiktoken
import sys
from openai import OpenAI, RateLimitError, APIError
from langchain_text_splitters import RecursiveCharacterTextSplitter
from .prompts import extract_category_system_prompt_from_document, CATEGORY_DEFINITIONS
from env_vars import DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, OPENAI_API_KEY

TABLE_NAME = "community_communitydoc"
MODEL_NAME = "gpt-4o"
UPDATE_BATCH_SIZE = 5 # records to update before committing to the DB

logger = logging.getLogger(__name__)



def count_tokens(text):

    try:
        encoding = tiktoken.encoding_for_model(MODEL_NAME)
    except KeyError:
        encoding = tiktoken.get_encoding("cl100k_base")
    return len(encoding.encode(text))



def categorize_text_with_llm(full_text, client, doc_id_for_logging):

    MODEL_CONTEXT_LIMIT = 128000
    MAX_RESPONSE_TOKENS = 8192
    SAFE_CHUNK_SIZE_CHARS = 16000 
    # prompt_template_tokens = count_tokens(extract_category_system_prompt_from_document)
    # EFFECTIVE_CONTEXT_LIMIT = MODEL_CONTEXT_LIMIT - (prompt_template_tokens + MAX_RESPONSE_TOKENS)

    total_doc_tokens = count_tokens(full_text)
    logger.info(f"Doc '{doc_id_for_logging}' contains ~{total_doc_tokens} tokens.")

    if len(full_text) < SAFE_CHUNK_SIZE_CHARS:
        logger.info("Document is within the context limit. Processing the entire text at once.")
        chunks = [full_text]
    else:
        logger.info("Document exceeds the context limit. Chunking the text...")
        text_splitter = RecursiveCharacterTextSplitter(chunk_size=16000, chunk_overlap=1000, length_function=len)
        chunks = text_splitter.split_text(full_text)

    logger.info(f"Processing document in {len(chunks)} chunk(s).")
    
    chunk_results = []
    processing_had_errors = False
    for i, chunk in enumerate(chunks):
        logger.info(f"Analyzing chunk {i+1}/{len(chunks)} for '{doc_id_for_logging}'...")
        user_prompt = f"Here is the text chunk to analyze:\n\n--- TEXT CHUNK ---\n{chunk}"
        
        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": extract_category_system_prompt_from_document},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
                max_tokens=MAX_RESPONSE_TOKENS
            )
            response_content = response.choices[0].message.content
            parsed_json = json.loads(response_content)
            chunk_results.append(parsed_json)
            logger.info(f"Successfully processed and parsed JSON from chunk {i+1}.")
            time.sleep(1) # Small delay to respect rate limits
        
        except json.JSONDecodeError as e:
            logger.error(f"JSONDecodeError on chunk {i+1} for doc {doc_id_for_logging}. The document will be retried. Error: {e}", exc_info=True)
            logger.warning(f"--- FAILED JSON CONTENT (doc {doc_id_for_logging}) ---\n{response_content}\n--- END FAILED CONTENT ---")
            processing_had_errors = True

        except RateLimitError as e:
            logger.error(f"Rate limit hit for doc {doc_id_for_logging}. Aborting for this file. It will be retried. Error: {e}")
            processing_had_errors = True
            break

        except (APIError, Exception) as e:
            logger.error(f"An API or unexpected error occurred on chunk {i+1} for doc {doc_id_for_logging}. The document will be retried. Error: {e}", exc_info=True)
            processing_had_errors = True
            parsed_json = json.loads(response.choices[0].message.content)
            chunk_results.append(parsed_json)
            logger.info(f"Successfully processed and parsed JSON from chunk {i+1}.")
            time.sleep(1) # Small delay to respect rate limits

        
    
    if processing_had_errors:
        return "FAILURE", None

    final_rules_data = {cat: [] for cat in CATEGORY_DEFINITIONS.keys()}
    for result in chunk_results:
        for category, items in result.items():
            if category in final_rules_data and isinstance(items, list):
                final_rules_data[category].extend(items)

    if not any(final_rules_data.values()):
        logger.warning(f"Processing for '{doc_id_for_logging}' completed successfully but resulted in an empty dataset.")
        return "EMPTY", {}

    return "SUCCESS", final_rules_data



def fetch_document_ids_to_process(conn):
    ids = []
    with conn.cursor() as cur:
        
        query = sql.SQL("""
            SELECT id
            FROM {table}
            WHERE 
                ocr_details IS NOT NULL AND ocr_details != ''
            AND 
                (compliance_categorised_document IS NULL OR compliance_categorised_document = '')
        """).format(table=sql.Identifier(TABLE_NAME))

        
        logger.info("Executing query to fetch all document IDs to be processed...")
        cur.execute(query)
        ids = [row[0] for row in cur.fetchall()]
    logger.info(f"Found {len(ids)} documents to process.")
    return ids


def main():
    conn = None
    total_docs_processed = 0
    start_time = time.time()

    try:
        conn = psycopg2.connect(
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
        )
        logger.info("Database connection successful.")

        try:
            openai_client = OpenAI(api_key=OPENAI_API_KEY)
            if not openai_client.api_key:
                raise ValueError("OPENAI_API_KEY environment variable not set.")
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}. Cannot proceed.")
            if conn: conn.close()
            return

        ids_to_process = fetch_document_ids_to_process(conn)

        if not ids_to_process:
            logger.info("No documents to process. Exiting.")
            return

        logger.info("\nStarting to process documents...\n" + "="*40)

        for doc_id in ids_to_process:
            ocr_text = None
            try:
                with conn.cursor() as cur:
                    query = sql.SQL("SELECT ocr_details FROM {table} WHERE id = %s").format(
                                                                                    table=sql.Identifier(TABLE_NAME)
                                                                                )
                    cur.execute(query, (doc_id,))
                    result = cur.fetchone()
                    if result:
                        ocr_text = result[0]
            except psycopg2.Error as db_error:
                logger.error(f"Failed to fetch ocr_text for Doc ID {doc_id}. Skipping. Error: {db_error}")
                conn.rollback()
                continue

            if not ocr_text:
                logger.warning(f"Could not find ocr_text for Doc ID {doc_id}, though it was in the initial list. Skipping.")
                continue

            logger.info(f"Processing Doc ID: {doc_id}")
            processing_status, categorized_data = categorize_text_with_llm(ocr_text, openai_client, str(doc_id))

            if processing_status == "FAILURE":
                logger.error(f"Processing failed for Doc ID {doc_id}. It will be skipped in this run and retried in the next.")
                continue

            try:
                with conn.cursor() as update_cur:
                    update_query = sql.SQL("""
                        UPDATE {table}
                        SET compliance_categorised_document = %s
                        WHERE id = %s
                    """).format(table=sql.Identifier(TABLE_NAME))

                    value_to_save = json.dumps(categorized_data)
            
                    update_cur.execute(update_query, (value_to_save, doc_id))
                
                if processing_status == "SUCCESS":
                    logger.info(f"Successfully staged update for Doc ID: {doc_id} with categorized data.")
                elif processing_status == "EMPTY":
                    logger.warning(f"Staged update for Doc ID {doc_id} with an empty object to mark it as processed.")
                    
                total_docs_processed += 1
            except psycopg2.Error as db_error:
                logger.error(f"Failed to update database for Doc ID {doc_id}. Error: {db_error}")
                conn.rollback() # Rollback the failed transaction

            # BATCH COMMIT 
            if total_docs_processed > 0 and total_docs_processed % UPDATE_BATCH_SIZE == 0:
                logger.info(f"Committing batch of {total_docs_processed % UPDATE_BATCH_SIZE or UPDATE_BATCH_SIZE} records to the database...")
                conn.commit()
        
        # Final commit for any remaining records
        logger.info("Committing final batch of records...")
        conn.commit()

    except psycopg2.Error as e:
        logger.critical(f"\nFATAL: A database error occurred: {e}")
        if conn:
            conn.rollback()
    except Exception as e:
        logger.critical(f"\nFATAL: An unexpected error occurred: {e}", exc_info=True)
    finally:
        if conn:
            conn.close()
        end_time = time.time()
        duration = end_time - start_time
        logger.info("\n" + "="*40 + "\nProcessing finished.")
        logger.info(f"Total documents successfully processed and updated: {total_docs_processed}")
        failed_count = len(ids_to_process) - total_docs_processed
        logger.info("Total documents Failed to be processed and updated: %d", failed_count)
        logger.info(f"Total time taken: {duration:.2f} seconds")

if __name__ == "__main__":

    logging.basicConfig(
        level=logging.INFO, 
        format='%(asctime)s - %(levelname)s - %(message)s'
    )

    main()
