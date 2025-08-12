import logging
from pdf2image import convert_from_path, pdfinfo_from_path
import pytesseract
import math
import random
import pandas as pd
import docx
import os
import re
from dateutil import parser
from .compliance_review_helper import process_ocr_text_for_categories_and_rules


# os.environ['TESSDATA_PREFIX'] = '/usr/share/tesseract-ocr/5/tessdata/'
# # Explicitly specify the path to the Tesseract executable
# pytesseract.pytesseract.tesseract_cmd = '/var/www/HOA-Ai-work/venv/bin/pytesseract'
# def get_ocr_engine(pdf_path, output_text_file):
#   # Convert PDF to images
#   images = convert_from_path(pdf_path, poppler_path='/usr/bin')

#   text = ''
#   for image in images:
#       # Use OCR to extract text from each image
#       text += pytesseract.image_to_string(image) + '\n'

#     # Remove newlines and extra spaces
#   cleaned_text = ' '.join(text.replace('\n', ' ').split())

#   # Save the cleaned text to a text document
#   with open(output_text_file, 'w', encoding='utf-8') as file:
#     file.write(cleaned_text)

#   return cleaned_text

##path for local
pytesseract.pytesseract.tesseract_cmd = "/usr/bin/tesseract"

##path for staging
#pytesseract.pytesseract.tesseract_cmd = os.getenv("TESSERACT_PATH", "/usr/local/bin/tesseract")


def get_ocr_engine(pdf_path, output_text_file):
    images = convert_from_path(pdf_path, poppler_path='/usr/bin')
    text = ''
    for image in images:
        text += pytesseract.image_to_string(image, lang='eng') + '\n'

    cleaned_text = ' '.join(text.replace('\n', ' ').split())
    with open(output_text_file, 'w', encoding='utf-8') as file:
        file.write(cleaned_text)
    return cleaned_text



# def get_ocr_engine_document(pdf_path):
#   # Convert PDF to images
#   images = convert_from_path(pdf_path, poppler_path='/usr/bin')

#   text = ''
#   for image in images:
#       # Use OCR to extract text from each image
#       text += pytesseract.image_to_string(image) + '\n'

#     # Remove newlines and extra spaces
#   cleaned_text = ' '.join(text.replace('\n', ' ').split())

#   return cleaned_text

# Configure logger
logger = logging.getLogger(__name__)
 

def get_ocr_engine_document(file_path):
    """
    Extracts text from PDF, DOCX, XLSX, or CSV files.
    

    Args:
        file_path (str): The path of the document.
    
    Returns:
        str: Extracted and cleaned text.
    """
    logger.info(f"Starting text extraction for file: {file_path}")
 
    try:
        text = ''
        categorised_ocr_text = None
        rules_categorised = None
 
        if file_path.lower().endswith('.pdf'):
            try:
                logger.info("Processing PDF file.")
                # Convert PDF pages to images
                info = pdfinfo_from_path(file_path, poppler_path='/usr/bin')
                num_pages = info['Pages']
                for page_number in range(1, num_pages + 1):
                    images = convert_from_path(file_path, poppler_path='/usr/bin', first_page=page_number, last_page=page_number)
                    for image in images:
                        text += pytesseract.image_to_string(image, lang='eng') + '\n'
                logger.info("PDF text extraction successful.")
            except Exception as e:
                error_message = f"Error extracting text from PDF: {str(e)}"
                logger.error(error_message)
                return {"error" : error_message}
 
        elif file_path.lower().endswith('.docx'):
            try:
                logger.info("Processing DOCX file.")
                # Extract text from DOCX
                doc = docx.Document(file_path)
                text = "\n".join([para.text for para in doc.paragraphs])
                logger.info("DOCX text extraction successful.")
            except Exception as e:
                error_message = f"Error extracting text from DOCX: {str(e)}"
                logger.error(error_message)
                return {"error" : error_message}
                
 
        elif file_path.lower().endswith('.xlsx'):
            try:
                logger.info("Processing XLSX file.")
                # Extract text from XLSX (reads all sheets and joins content)
                df = pd.read_excel(file_path, sheet_name=None)
                text = "\n".join(df[sheet].to_string(index=False) for sheet in df)
                logger.info("XLSX text extraction successful.")
            except Exception as e:
                error_message = f"Error extracting text from XLSX: {str(e)}"
                logger.error(error_message)
                return {"error" : error_message}
 
        elif file_path.lower().endswith('.csv'):
            try:
                logger.info("Processing CSV file.")
                # Extract text from CSV
                df = pd.read_csv(file_path)
                text = df.to_string(index=False)
                logger.info("CSV text extraction successful.")
            except Exception as e:
                error_message = f"Error extracting text from CSV: {str(e)}"
                logger.error(error_message)
                return {"error" : error_message}
 
        else:
            error_message = "Unsupported file format"
            logger.warning(f"{error_message}: {file_path}")
            return {"error" : error_message}
 
    except Exception as e:
        error_message = f"Unexpected error occurred: {str(e)}"
        logger.exception(error_message)
        return {"error" : error_message}
    
    if not text.strip():
        logger.warning(f"No text could be extracted from {file_path}.")
        return {"error": "No text extracted from file"}

    if file_path.lower().endswith(('.pdf', '.docx')):
        logger.info("File is a PDF/DOCX. Starting LLM processing...")
        
        processed_data = process_ocr_text_for_categories_and_rules(text)

        if processed_data.get("error"):
            error_message = f"LLM processing failed: {processed_data['error']}"
            logger.error(error_message)
            return {"error": error_message}

        categorised_ocr_text = processed_data.get("categorised_compliance")
        rules_categorised = processed_data.get("categorised_rules")

        if categorised_ocr_text is None or rules_categorised is None:
            error_message = "LLM processing returned an unexpected data structure."
            logger.error(error_message)
            return {"error": error_message}
            
        logger.info("LLM processing successful.")
    else:
        logger.info(f"File type '{file_path.split('.')[-1]}' does not require LLM processing. Skipping.")
 
    cleaned_text = ' '.join(text.replace('\n', ' ').split())
    logger.info("Text cleaning successful.")
    
    return {
        "cleaned_text": cleaned_text,
        "categorised_ocr_text": categorised_ocr_text,
        "rules_categorised": rules_categorised
    }



def generate_no():
    digits = "0123456789"
    OTP = ""
    for i in range(4):
        OTP += digits[math.floor(random.random() * 10)]
    return OTP

