from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from werkzeug.utils import secure_filename
from flask_jwt_extended import JWTManager, create_access_token, jwt_required, get_jwt_identity
from core.document_reading import get_document_reading
from env_vars import DEV_MYSQL_ROOT, RULES_DOC_PATH, SECRET_KEY, JWT_SECRET_KEY, DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT, AWS_STORAGE_BUCKET_NAME
from core.db_model import db,auth_user
from core.community_creation import create_community_rules_creation_from_model,create_community_rules_creation_from_document, create_community_with_external_data, create_community_rules_with_external_data, create_community_from_old_and_new_data_comparison
from core.prompts import community_creation_system_prompt_from_model, rules_creation_system_prompt_from_model, rules_regulation_system_prompt_from_document,community_overview_system_prompt_from_documnet_text, rules_regulation_system_prompt_from_old_and_new_rules_comparison
from core.helper import normalize_location
import json
import tempfile
import re
import pandas as pd
from io import BytesIO
from core.hoa_community_services import local_vendors_fnders_funtion, System_Prompt_for_Local_Vendor_Finder, System_Prompt_Local_Healthcare_Resource_Finder, education_system_prompt, System_Prompt_for_Community_Experts_Finder, get_vendors_for_location, get_vendor_details
from core.ocr_engine import get_ocr_engine, generate_no,get_ocr_engine_document
from core.hoa_assistant_bot_work import chatbot_question_answer_function, realestate_chatbot,market_insights_chatbot, mortgage_solutions_chatbot, home_insurance_chatbot
from core.hoa_chatbot_training_doc_file import create_normalized_txt,vector_embedding_fun,folders_vector_embedding_fun, delete_vectors, update_version_date, update_community_rules_vector_metadata
from core.vector_size_checking_file import process_file
from core.validate_community_city import validate_community_name
from core.community_embedding import store_community_vectors, store_community_vectors_with_metadata,store_minimal_community_vectors
from core.bulk_comm_overview_rules import read_excel_for_bulk_overview_rules, generate_bulk_overview_and_rules, get_next_filename   
# from core.validate_community_city import validate_community_with_city , fetch_community_info
import os
import sys
import requests
import shutil
from datetime import timedelta, datetime
import logging
import uuid
import psycopg2
from psycopg2 import Error as Psycopg2Error
from contextlib import contextmanager  
from werkzeug.exceptions import BadRequest
from core.final_compliance_review import compare_category_statutes
from core.compliance_review_helper import get_final_compliance_doc, create_final_rule_docs
from core.prompts import CATEGORY_DEFINITIONS

# from core.super_admin_infor_Ai_train
from core.training_api_helpers import managed_db_connection, OCRError, VectorEmbeddingError, process_documents_ocr, process_community_rules

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - [%(levelname)s] - %(message)s',
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

CORS(app, resources={r"/*": {"origins": "*"}}, allow_headers=["Content-Type"])
cors = CORS(app, resources={r"/*": {"origins": ["*"], "methods": ["GET", "POST"], "allowed_headers": ["Content-Type"]}})
# JWT Configuration
app.config['JWT_SECRET_KEY'] = JWT_SECRET_KEY
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = False  # Disable expiration for tokens
jwt = JWTManager(app)

# Database configuration
app.config['SQLALCHEMY_DATABASE_URI'] = DEV_MYSQL_ROOT
app.config['SECRET_KEY'] = SECRET_KEY
db.init_app(app)


# Endpoint to generate JWT token (without login)
@app.route("/generate_token", methods=["POST"])
def generate_token():
    user_identity = request.json.get("identity", "guest_user")  # Default to "guest_user" if identity is not provided
    
    if not isinstance(user_identity, str):
        return jsonify({"msg": "Identity must be a string"}), 400

    # Dynamically generate token with identity as a string
    access_token = create_access_token(identity=user_identity)
    return jsonify(access_token=access_token), 200

## Jwt Authentication timeout is 10 min 
@app.route("/generate_token_ten_min", methods=["POST"])
def get_generate_token():
    user_identity = request.json.get("identity", "guest_user")  # Default to "guest_user" if identity is not provided
    
    if not isinstance(user_identity, str):
        return jsonify({"msg": "Identity must be a string"}), 400

    # Set token expiration time to 10 minutes
    access_token = create_access_token(identity=user_identity, expires_delta=timedelta(minutes=10))
    return jsonify(access_token=access_token), 200

@app.route("/login", methods=["POST"])
def login():
    data = request.json
    if not data or "client_id" not in data or "client_secret" not in data:
        return jsonify({"msg": "Missing client_id or client_secret"}), 400

    client_id = data["client_id"]
    client_secret = data["client_secret"]

    # Query the user from the database
    user = auth_user.query.filter_by(client_id=client_id, client_secret=client_secret).first()

    if not user:
        return jsonify({"msg": "Invalid client_id or client_secret"}), 401

    # Generate access token with 10 minutes expiration
    access_token = create_access_token(identity=user.client_id, expires_delta=timedelta(minutes=10))
    return jsonify(access_token=access_token), 200

# Creating the community and rules from GPT model.
@app.route("/create_new_community", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_create_new_community():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token
        data = request.get_json()

        community_name = data.get("community_name", None)
        community_city = data.get("city", None)

        ## Inputs are in upper case
        community_name = community_name.strip().upper()
        community_city = community_city.strip().upper()
        corrected_community_name = validate_community_name(community_name,community_city)
        # print("corrected_community_name============>",corrected_community_name)

       
        # Extract the community overview from the model
        community_overview_result = create_community_with_external_data(
            community_creation_system_prompt_from_model, corrected_community_name, community_city
        )
        # print(f"### Community Overview Result: {community_overview_result}")

        # Load the JSON response into a Python dictionary
        data = json.loads(community_overview_result)

        if data.get("status") == 200:
            # Extract the desired values
            community_overview = data.get("community_overview", {})
            community_city = data.get("community_city", "N/A")
            community_state = data.get("community_state_code", "N/A")
            community_state_name = data.get("community_state", "N/A")
            community_name = data.get("corrected_community_name", "N/A")

            # Display the data
            print("Community Overview:\n", community_overview, "\n")
            print("Community City:", community_city)
            print("Community State:", community_state)
            print("community_state_name:", community_state_name)
            print("community_name", corrected_community_name)
           
            # #Extract the community rules and regulations
            
            community_rules_regulation_result = create_community_rules_with_external_data(rules_creation_system_prompt_from_model, corrected_community_name, community_city)
            print("Community Rules:\n #### ", community_rules_regulation_result)
            rules_data = json.loads(community_rules_regulation_result)
           

            community_rules = rules_data.get("community_rules", {})
            print("Community Rules:\n", community_rules)

            # Format rules as a dictionary
            formatted_rules = {}

            if not community_rules:
                print("No community rules found.")
            else:
                for section, rules in community_rules.items():
                    formatted_rules[section] = rules  # Store as key-value pairs
            
               # **Store response in Pinecone**
            vector_data = {
                "community_overview": community_overview,
                "community_address": f"{community_city}, {community_state}",
                "community_state": community_state,
                "community_city": community_city,
                "community_rule": formatted_rules,
                "community_state_name": community_state_name,
                "community_name": corrected_community_name,
            }
            vector_store_response = store_community_vectors(vector_data)

            if vector_store_response.get("status") != "success":
                return jsonify({
                    "message": vector_store_response.get("message", "Failed to store vector"),
                    "response_code": 500
                })

            vector_id = vector_store_response.get("vector_id")
            # print("The vector id I wanted", vector_id)
            

            return jsonify({
                    "community_overview": community_overview,
                    "community_address": f"{community_city}, {community_state}",
                    "community_state": community_state,
                    "community_city": community_city,
                    "community_rule": formatted_rules,
                    "community_state_name": community_state_name,
                    "community_name": corrected_community_name,
                    "community_vector_ids": vector_id,
                    "response_code": 200
                })  
        else:
            return jsonify({
                "message": data.get("message"),
                "response_code": 404

            })

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})


##Extracting the Community overview information from text uploaded document
@app.route("/community_overview_from_doc", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_community_overview_from_doc():
    current_user = get_jwt_identity()  # Get current user from JWT token

    # Get the file URL from the request
    # pdf_file_url = request.form.get('pdf_file_data')

    data = request.get_json()
    
    # Access the `location_name` field from the JSON body
    pdf_file_url = data.get("pdf_file_url", None)

    if not pdf_file_url:
        return jsonify({"error": "No file URL provided", 'response_code': 400}), 400

    # Generate a temporary file path
    uploaded_filename = secure_filename(os.path.basename(pdf_file_url))
    temp_file_path = os.path.join("/tmp", uploaded_filename)

    try:
        # Download the file from the URL
        response = requests.get(pdf_file_url)
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch the file from the provided URL", 'response_code': 400}), 400

        # Save the file locally
        with open(temp_file_path, 'wb') as file:
            file.write(response.content)

        generate_no_value = generate_no()
        # Output path for OCR result
        file_output_path = f"{RULES_DOC_PATH}/community_doc_text_file/overview_extracted_file{generate_no_value}.txt"

        # Run OCR engine
        ocr_result = get_ocr_engine(temp_file_path, file_output_path)

        # Simulate the community rules extraction logic
        community_overview_result = create_community_rules_creation_from_document(
            community_overview_system_prompt_from_documnet_text, ocr_result
        )

        return jsonify({"community_rules-info": community_overview_result, 'response_code': 200})

    except Exception as e:
        return jsonify({"error": str(e), 'response_code': 500}), 500

    finally:
        # Clean up the temporary file
        if os.path.exists(temp_file_path):
            os.remove(temp_file_path)
            os.remove(file_output_path)

##Extracting the Community Rules and Regulation information from text uploaded document
@app.route("/community_rules_from_doc", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_community_rules_from_doc():
    current_user = get_jwt_identity()  # Get current user from JWT token

    # Get the file URL from the request
    # pdf_file_url = request.form.get('pdf_file_data')

    data = request.get_json()
    
    # Access the `location_name` field and old doc rules from the JSON body
    pdf_file_url = data.get("pdf_file_url", None)
    old_doc_rules = data.get("old_doc_rules", None)
    vector_id = data.get("vector_id", None)

    if not pdf_file_url:
        return jsonify({"error": "No file URL provided", 'response_code': 400}), 400

    # Generate a temporary file path
    uploaded_filename = secure_filename(os.path.basename(pdf_file_url))
    temp_file_path = os.path.join("/tmp", uploaded_filename)

    try:
        # Download the file from the URL
        response = requests.get(pdf_file_url)
        print(f"###### {response}")
        if response.status_code != 200:
            return jsonify({"error": "Failed to fetch the file from the provided URL", 'response_code': 400}), 400

        # Save the file locally
        with open(temp_file_path, 'wb') as file:
            file.write(response.content)

        # Output path for OCR result
        generate_no_value = generate_no()
        # Output path for OCR result
        file_output_path = f"{RULES_DOC_PATH}/community_doc_text_file/rules_extracted_file{generate_no_value}.txt"
        # file_output_path = f"/home/tusharmore/Desktop/HOA_Project_work/HOA_AI_DEVELOPMENT/HOA-Ai-work/community_doc_text_file/rules_extracted_file{generate_no_value}.txt"
        # file_output_path = f"/home/rushikeshmargode/Desktop/Projects/HOA-Ai-work/community_doc_text_file/rules_extracted_file{generate_no_value}.txt"

        # Run OCR engine
        ocr_result = get_ocr_engine(temp_file_path, file_output_path)
        # print(f"%%%%%  {ocr_result}")

        # Simulate the community rules extraction logic
        community_overview_result = create_community_rules_creation_from_document(
            rules_regulation_system_prompt_from_document, ocr_result
        )
        
        community_rules_compared_output = create_community_from_old_and_new_data_comparison(rules_regulation_system_prompt_from_old_and_new_rules_comparison, community_overview_result, old_doc_rules)

        # Ensure `community_rule` is a valid dictionary before returning
        community_rules_dict = json.loads(community_rules_compared_output) if isinstance(community_rules_compared_output, str) else community_rules_compared_output
        update_response = None
        if vector_id:
            update_response = update_community_rules_vector_metadata(vector_id, json.dumps(community_rules_dict))

        return jsonify({
            "community_rule": community_rules_dict,
            "vector_update_status": update_response,
            'response_code': 200
        })

    except Exception as e:
        return jsonify({"error": str(e), 'response_code': 500}), 500

    finally:
        # Clean up the temporary file
        for path in [temp_file_path, file_output_path]:
            if os.path.exists(path):
                os.remove(path)


##Health local vendors api creation 
@app.route("/health_local_vendors", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_health_local_vendors():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token
        # pdf_file_data = request.files.get('file')
        # location_name = request.form.get('location_name')

        data = request.get_json()
        
        # Access the `location_name` field from the JSON body
        location_name = data.get("location_name", None)
        ## Inputs are in upper case
        # location_name = location_name.strip().upper()
        refined_location_name = normalize_location(location_name)
        # print("refined_location_name==============>", refined_location_name)
    
        health_local_vendors_result = local_vendors_fnders_funtion(System_Prompt_Local_Healthcare_Resource_Finder, refined_location_name)
        # print(f"Result ####### {health_local_vendors_result}")

        # Parse the JSON
        vendors_data = json.loads(health_local_vendors_result)

        # Extract categories and vendors
        categories = vendors_data["categories"]

        # Organize vendors by category
        vendors_by_category = {}
        for category in categories:
            category_name = category["category"]
            vendors_by_category[category_name] = category["list"]

        # print(f"$$$$$$ {vendors_by_category}")

        return jsonify({"health_local_vendors_result":vendors_by_category, 'response_code': 200})

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})


##Local Vendors list like automotive service and so on.....
@app.route("/services_local_vendors", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_services_local_vendors():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token
        # pdf_file_data = request.files.get('file')
        # location_name = request.form.get('location_name')

        data = request.get_json()
    
        # Access the `location_name` field from the JSON body
        location_name = data.get("location_name", None)
        ## Inputs are in upper case
        location_name = location_name.strip().upper()
    
    
        services_local_vendors_result = local_vendors_fnders_funtion(System_Prompt_for_Local_Vendor_Finder, location_name)
        # print(f"Result ####### {services_local_vendors_result}")

        # Parse the JSON
        vendors_data = json.loads(services_local_vendors_result)

        # Extract categories and vendors
        categories = vendors_data["categories"]

        # Organize vendors by category
        vendors_by_category = {}
        for category in categories:
            category_name = category["category"]
            vendors_by_category[category_name] = category["list"]

        # print(f"$$$$$$ {vendors_by_category}")


        return jsonify({"services_local_vendors_result":vendors_by_category, 'response_code': 200})
    
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})
    

@app.route("/gplaces_services_local_vendors", methods=["POST"])
@jwt_required()
def fetch_vendors_by_location():
    try:
        data = request.get_json()

        if not data or 'location_name' not in data:
            return jsonify({'error': 'Missing location in request'}), 400

        location = data['location_name']
        vendor_data = get_vendors_for_location(location)

        # If vendor_data is already a dictionary, no need to load it again
        vendors_data_ = vendor_data

        # Extract categories and vendors
        categories = vendors_data_["categories"]

        # Organize vendors by category
        vendors_by_category = {}
        for category in categories:
            category_name = category["category"]
            vendors_by_category[category_name] = category["list"]

        return jsonify({"services_local_vendors_result": vendors_by_category, 'response_code': 200})

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@app.route("/education_service", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_education_services():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token
        # pdf_file_data = request.files.get('file')
        # location_name = request.form.get('location_name')

        data = request.get_json()
    
        # Access the `location_name` field from the JSON body
        location_name = data.get("location_name", None)
        ## Inputs are in upper case
        # location_name = location_name.strip().upper()
        print(f"location_name  {location_name}")

        refined_location_name = normalize_location(location_name)
        # print("refined_location_name==========>", refined_location_name)
        education_services_result = local_vendors_fnders_funtion(education_system_prompt, refined_location_name)
        # print(f"Result ####### {education_services_result}")

        education_data = json.loads(education_services_result)

        # Extract categories 
        categories = education_data["categories"]

         # Organize education services+ by category
        education_by_category = {}
        for category in categories:
            category_name = category["category"]
            education_by_category[category_name] = category["list"]

        return jsonify({"education_result":education_by_category, 'response_code': 200})
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})

## Ai chatbot work 
@app.route("/hoa_assistant_bot", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def new_get_assistant_bot():
    try:
        question = request.form.get("question")
        session_id = request.form.get("session_id")
        community_name = request.form.get("community_name")
        print(f"community_name $$$ {community_name}")

        user_input = f"input_query:{question} and community_name is {community_name}"

        result = chatbot_question_answer_function(question,session_id,community_name)
        if result is None:
            return make_response(jsonify({"error": "Failed to process the request"}), 500)

        return jsonify({"result": result, 'response_code': 200})
   
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})
    


## Endpoint for Real Estate Q&A Bot
@app.route("/realestate_hoa_assistant_bot", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def realestate_assistant_bot():
    try:
        question = request.form.get("question")
        session_id = request.form.get("session_id")
        
        result = realestate_chatbot(question, session_id)

        if result is None:
            return make_response(jsonify({"error": "Failed to process the request"}), 500)

        return jsonify({"result": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error: {str(e)}", "response_code": 500})
    

    
##Endponit for market_insights_chatbot
@app.route("/market_insights_hoa_assistant_bot", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def market_insights_assistant_bot():
    try:
        question = request.form.get("question")
        session_id = request.form.get("session_id")
        
        result = market_insights_chatbot(question, session_id)

        if result is None:
            return make_response(jsonify({"error": "Failed to process the request"}), 500)

        return jsonify({"result": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error: {str(e)}", "response_code": 500})
    

##Endponit for mortgage_solutions_chatbot
@app.route("/mortgage_solutions_hoa_assistant_bot", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def mortgage_solutions_assistant_bot():
    try:
        question = request.form.get("question")
        session_id = request.form.get("session_id")
        
        result = mortgage_solutions_chatbot(question, session_id)

        if result is None:
            return make_response(jsonify({"error": "Failed to process the request"}), 500)

        return jsonify({"result": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error: {str(e)}", "response_code": 500})
    



##Endponit for home_insurance_chatbot
@app.route("/home_insurance_hoa_assistant_bot", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def home_insurance_assistant_bot():
    try:
        question = request.form.get("question")
        session_id = request.form.get("session_id")
        
        result = home_insurance_chatbot(question, session_id)

        if result is None:
            return make_response(jsonify({"error": "Failed to process the request"}), 500)

        return jsonify({"result": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error: {str(e)}", "response_code": 500})

    

##This endpoint is used for vector embedding creations
@app.route("/community_document_training_ai", methods=["POST"])
@jwt_required()
def get_hoa_community_document_embedding():
    ocr_summary = []
    rules_summary = []

    try:
        current_user = get_jwt_identity()
        
        data = request.get_json()
        if not data or not isinstance(data, dict):
            logger.error("Request failed: Missing or invalid JSON body.")
            return jsonify({
                'message': 'Invalid request: Missing or malformed JSON body.',
                'ocr_summary': [], "rules_summary": [], "response_code": 400
            }), 400

        required_keys = ["documents", "old_doc_rules", "vector_id", "community_id"]
        if not all(key in data for key in required_keys):
            logger.warning("Request received with missing required fields.")
            return jsonify({
                'message': f"Malformed request. Missing one or more required keys: {', '.join(required_keys)}",
                'ocr_summary': [], "rules_summary": [], "response_code": 400
            }), 400

        documents_to_process = data.get("documents", [])
        old_doc_rules = data.get("old_doc_rules")
        rule_vector_id = data.get("vector_id")
        community_id = data.get("community_id")
        version_date = data.get("version_date")

        if documents_to_process:
            ocr_summary = process_documents_ocr(documents_to_process, community_id)
        else:
            logger.warning("No documents provided in the 'documents' list.")
            ocr_summary.append({"doc_id" : None, "status": "Skipped", "reason": "No documents were provided to process."})

        if old_doc_rules and rule_vector_id and community_id:
            rules_summary = process_community_rules(old_doc_rules, community_id, rule_vector_id, version_date)
        else:
            logger.warning("Skipping rules processing due to missing 'old_doc_rules', 'rule_vector_id', or 'community_id'.")
            rules_summary.append({
                "community_id": community_id,
                "vector_id": rule_vector_id,
                "status": "Skipped", 
                "reason": "Missing required data for rule processing."
            })
            
        logger.info("Batch processing complete. Returning combined ocr_summary and rules_summary.")
        return jsonify({
            'message': 'Batch processing complete.',
            'ocr_summary': ocr_summary,
            "rules_summary": rules_summary,
            "response_code": 200
        }), 200

    except Exception as e:
        # This is a catch-all for unexpected errors in the main route handler itself,
        # e.g., a problem with get_jwt_identity() or request.get_json().
        logger.critical(f"A critical error occurred in the main request handler: {e}", exc_info=True)

        final_ocr_summary = ocr_summary or {"doc_id" : "processing ocr and categorise failed" , "status": "Failed", "reason": f'A critical server error occurred: {e}'}
        final_rules_summary = rules_summary or {"vector_update_status" : "Error Processing rules" ,"community_id" : community_id, "vector_id" : rule_vector_id, "status" : "Failed"}

        return jsonify({
            'message': f'A critical server error occurred: {e}',
            'ocr_summary': final_ocr_summary,
            'rules_summary': final_rules_summary,
            "response_code": 500
        }), 500

##Super admin Ai training endpoint
@app.route("/super_admin_ai_training", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_super_admin_ai_training():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token

        data = request.get_json()
    
        # Access the `pdf_file_url and url link, text content` field from the JSON body
        # pdf_file_url = data.get("pdf_file_url", None)
        text_content = data.get("text_content", None)
        # text_content = request.form.get("text_content")
        information_name = data.get("information_name", None)

        model_headline_text = f"Please use the {information_name} information below for your reference. If a user asks a query related to this information, you can use it to provide an appropriate response."
        print(f"%%%%### {model_headline_text}")
        vectors_text = f"{model_headline_text}\n\n{text_content}"
            
        #generating random numbers
        generate_no_value = generate_no()
        #file-path 
        # file_path = f"/home/tusharmore/Desktop/HOA_Project_work/HOA_AI_DEVELOPMENT/HOA-Ai-work/chatbot_community_training_doc/ai_tarining_file{generate_no_value}.txt"
        file_path = f"{RULES_DOC_PATH}/chatbot_community_training_doc/ai_tarining_file{generate_no_value}.txt"
        # Save the file locally
        with open(file_path, 'wb') as file:
            # file.write(model_headline_text)
            file.write(vectors_text.encode('utf-8'))

        #for create the mulptiple files as per vector size
        output_dir=f'./chunks_output{generate_no_value}' 

        ##Checking text sizein file 
        text_size_result = process_file(file_path,output_dir)
        print(f"text_size_result  {text_size_result}")
        if text_size_result == True :
            vector_result = vector_embedding_fun(file_path)
            print(f"&&&& {vector_result}")
            # os.remove(file_path)
            return jsonify({"result": "Successfully uploaded", 'response_code': 200})
        else:
            folder_path = f"{RULES_DOC_PATH}/{text_size_result}"
            # folder_path = f"/home/tusharmore/Desktop/HOA_Project_work/HOA_AI_DEVELOPMENT/HOA-Ai-work/{text_size_result}"
            folders_vector_result = folders_vector_embedding_fun(folder_path)
            print(f"folders_vector_result $$$  {folders_vector_result}")
            # shutil.rmtree(folder_path) 

            return jsonify({"result": "Successfully uploaded", 'response_code': 200})
 
        # return "Done"

    
    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})
    


##Health local vendors api creation 
@app.route("/community_experts_listing", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_community_experts_listing():
    try:
        current_user = get_jwt_identity()  # Get current user from JWT token
        # pdf_file_data = request.files.get('file')
        # location_name = request.form.get('location_name')

        data = request.get_json()
        
        # Access the `location_name` field from the JSON body
        location_name = data.get("location_name", None)
        ## Inputs are in upper case
        # location_name = location_name.strip().upper()
        refined_location_name = normalize_location(location_name)
    
        community_experts_result = local_vendors_fnders_funtion(System_Prompt_for_Community_Experts_Finder, refined_location_name)
        

        # Parse the JSON
        experts_data = json.loads(community_experts_result)

        # Extract categories and expert details
        categories = experts_data["categories"]

        # Organize experts by category
        experts_by_category = {}
        for category in categories:
            category_name = category["category"]
            experts_by_category[category_name] = category["list"]


        return jsonify({"community_experts_result":experts_by_category, 'response_code': 200})

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})
    

# Configure upload folder
UPLOAD_FOLDER = 'uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# Allowed extensions for file upload
ALLOWED_EXTENSIONS = {'xlsx'}

# Function to check allowed file extensions
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS




# Endpoint to process the Excel file, call the API, and return the updated file
@app.route("/bulk_community_overview_rules", methods=["POST"])
def bulk_community_overview_rules_fun():
    # Check if a file is present in the request
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request"}), 400

    file = request.files['file']

    # Check if a file is selected
    if file.filename == '':
        return jsonify({"error": "No file selected for uploading"}), 400

    # Check if the file has an allowed extension
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(file_path)

        # Read the Excel file
        df = pd.read_excel(file_path)
        if df is not None:
            # Ensure 'Overview' and 'Rules' columns exist
            if 'Overview' not in df.columns:
                df['Overview'] = ''
            if 'Rules' not in df.columns:
                df['Rules'] = ''
            if 'State' not in df.columns:
                df['State'] = ''

            api_url = 'https://sdeiaiml.com:9024/create_new_community'  # Replace with your actual API endpoint

            for index, row in df.iterrows():
                community_name = row.get('Community Name')
                city = row.get('City')

                if pd.notna(community_name) and pd.notna(city):
                    overview, rules, state = generate_bulk_overview_and_rules(api_url, community_name, city)
                    print("this is overview================>",overview)
                    print("this is rules================>",rules)

                    df.at[index, 'Overview'] = overview
                    df.at[index, 'Rules'] = rules
                    df.at[index, 'State'] = state

                else:
                    print(f"Skipping row {index + 1} due to missing data.")

            # Save the updated DataFrame to a BytesIO object
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, index=False)
            output.seek(0)

            # Remove the uploaded file after processing
            os.remove(file_path)
            # Get the next available filename
            output_path = get_next_filename()
            df.to_excel(output_path, index=False)

            return send_file(output_path, as_attachment=True, download_name=output_path, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        else:
            return jsonify({"error": "Error reading the Excel file"}), 500
    else:
        return jsonify({"error": "Allowed file types are xlsx"}), 400
    

@app.route("/delete_vectors", methods=["DELETE"])
@jwt_required()
def delete_pinecone_vector():
    try:
        ids = request.json.get("ids", [])
        if not ids:
            return jsonify({"message": "No IDs provided", "response_code": 400})

        result = delete_vectors(ids)
        return jsonify({"message": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error processing request: {e}", "response_code": 500})
    


@app.route("/update_version_date", methods=["PUT"])
@jwt_required()
def update_date():
    try:
        ids = request.json.get("ids", [])
        version_date = request.json.get("version_date")
        if not ids:
            return jsonify({"message": "No IDs provided", "response_code": 400})
        
        if not version_date:
            return jsonify({"message": "No date provided", "response_code": 400})

        result = update_version_date(ids, version_date)
        return jsonify({"message": result, "response_code": 200})

    except Exception as e:
        return jsonify({"message": f"Error processing request: {e}", "response_code": 500})
    


@app.route("/create_community_with_metadata", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_create_new_community_with_metadata():
    current_user = get_jwt_identity()  # Get current user from JWT token
    data = request.get_json()

    community_name = data.get("community_name", None)
    community_city = data.get("community_city", None)
    community_overview = data.get("community_overview", None)
    community_rules = data.get("community_rules", None)

    vector_data = {
            "community_name": community_name,
            "community_city": community_city,
            "community_overview": community_overview,
            "community_rules" : community_rules      
        }
    
    vector_store_response = store_community_vectors_with_metadata(vector_data)

    return vector_store_response 
      

@app.route("/community_rules_from_doc_new", methods=["POST"])
@jwt_required()  # Protect this route with JWT
def get_community_rules_from_doc_new():
    current_user = get_jwt_identity()  # Get current user from JWT token
    logging.info(f"Request received for new community rule generation from user: {current_user}")
    
    data = request.get_json()
    if not data:
        logging.error("Request failed: Missing or invalid JSON body.")
        return jsonify({"error": "Invalid request: Missing or malformed JSON body."}), 400
    
    old_doc_rules = data.get("old_doc_rules", None)
    vector_id = data.get("vector_id", None)
    community_id = data.get("community_id", None)
    version_date = data.get("version_date", None)

    if not community_id or not old_doc_rules:
        error_msg = "Missing required field(s). 'community_id' and 'old_doc_rules' are required."
        logging.error(f"Request from {current_user} failed: {error_msg}")
        return jsonify({"error": error_msg}), 400
   
    rule_dict = {key: [value] for key, value in old_doc_rules.items()}
    if not isinstance(rule_dict, dict):
        error_msg = "Invalid type for 'old_doc_rules'. Must be a JSON object (dict)."
        logging.error(f"Request from {current_user} failed: {error_msg}")
        return jsonify({"error": error_msg}), 400
        
    logging.info(f"Processing request for community_id: {community_id}. Version date: {version_date or 'None'}")

    try:
        community_rules_dict = create_final_rule_docs(
            community_id=community_id, 
            old_rule_doc=rule_dict, 
            version_date=version_date
        )
        
        vector_update_status = "Not attempted. No vector_id provided."
        if vector_id:
            logging.info(f"Attempting to update vector metadata for vector_id: {vector_id}")
            update_response = update_community_rules_vector_metadata(vector_id, json.dumps(community_rules_dict))
            vector_update_status = update_response or "Update call succeeded but returned no status."
        
        logging.info(f"Successfully generated rules for community_id: {community_id}")

        return jsonify({
            "status" : "Success",
            "message": "Community rules generated and updated successfully.",
            "community_rule": community_rules_dict,
            "vector_update_status": vector_update_status
        }), 200

    except ValueError as ve:
        logging.error(f"Invalid input for community_id {community_id}. Error: {ve}", exc_info=True)
        return jsonify({"error": f"Bad Request: {ve}"}), 400

    except RuntimeError as re:
        logging.critical(f"A runtime error occurred for community_id {community_id}. Error: {re}", exc_info=True)
        return jsonify({"error": f"Internal Server Error: Could not process the request due to a backend issue. Details: {re}"}), 500

    except Exception as e:
        logging.critical(f"An unexpected error occurred while processing for community_id {community_id}. Error: {e}", exc_info=True)
        return jsonify({"error": "An unexpected internal server error occurred. The support team has been notified."}), 500


@app.route('/community_compliance_categories_from_doc', methods=['POST'])
@jwt_required()
def community_compliance_categories_from_doc():
    """
    Analyzes a new text document to generate compliance categories, optionally
    merges them with an existing document, and performs a final compliance review.
    """
    try:
        data = request.get_json()
        if not data:
            raise BadRequest("Invalid or missing JSON payload.")

        community_id_str = data.get("community_id", "")
        if not community_id_str:
            raise BadRequest("community_id required to create compliance review.")
        try:
            uuid.UUID(community_id_str)
        except ValueError:
            raise BadRequest(f"community_id must be a valid UUID. Received: '{community_id_str}'")
        
        community_type = data.get("community_type", "")
        if not community_type:
            raise BadRequest("community_type required to create compliance review.")

        print("Starting compliance analysis")

        final_category_doc = get_final_compliance_doc(community_id_str)
        print('final_category_doc',final_category_doc)

        if isinstance(final_category_doc, str):
            final_category_doc = json.loads(final_category_doc)
            
        if not isinstance(final_category_doc, dict):
            print("Internal processing error: A helper function returned an invalid data type.")
            raise TypeError("An internal helper function returned an unexpected data type.")

        compliance_review_result = compare_category_statutes(final_category_doc, community_type)
        # print("compliance_review_result===========>", compliance_review_result)
        # Ensure all categories exist in compliance_review_result as empty lists
        category_definitions = CATEGORY_DEFINITIONS
        for category in category_definitions.keys():
            if category not in compliance_review_result:
                compliance_review_result[category] = {}

        print("Compliance analysis completed successfully.")

        return jsonify({
            "community_compliance_category_doc": final_category_doc,
            "compliance_review_result": compliance_review_result
        }), 200

    except BadRequest as e: 
        print(f"Client Error - Bad Request: {e}")
        return jsonify({"error": e.description, "response_code": 400}), 400

    except (ValueError, TypeError) as e:
        print(f"Data Processing Error: {e}")
        return jsonify({"error": str(e), "response_code": 400}), 400

    except Exception as e:
        print(f"An unexpected internal server error occurred: {e}")
        return jsonify({"error": "An internal server error occurred.", "response_code": 500}), 500



# Creating the community manully.
@app.route("/create_new_community_manually", methods=["POST"])
@jwt_required()
def create_new_community_manually():
    try:
        data = request.get_json()

        # Get and sanitize inputs
        community_name = data.get("community_name", "").strip().upper()
        community_city = data.get("community_city", "").strip().upper()

        print(f"Received community name: {community_name}, city: {community_city}")

        # Validate community name using GPT
        validated_community_name = validate_community_name(community_name, community_city)
        print(f"Validated community name: {validated_community_name}")

        # Prepare minimal vector data
        vector_data = {
            "community_name": validated_community_name,
            "community_city": community_city,
            "community_rule": {},  
            "community_overview": {},  
            "community_address": f"{community_city}",  
            "community_state": "",  
            "community_state_name": "",  
        }
        print(vector_data, "----------------------")

        # Store to Pinecone
        vector_store_response = store_minimal_community_vectors(vector_data)

        if vector_store_response.get("status") != "success":
            return jsonify({
                "message": vector_store_response.get("message", "Failed to store vector"),
                "response_code": 500
            })

        vector_id = vector_store_response.get("vector_id")

        return jsonify({
            "message": "Community data stored successfully",
            "community_overview": "",
            "community_city": community_city,
            "community_address": "",
            "community_state_name": "",
            "community_state": "",
            "community_rule": "",
            "community_name": validated_community_name,
            "community_vector_ids": vector_id,
            "response_code": 200
        })

    except Exception as e:
        return jsonify({'message': f'Error: {str(e)}', "response_code": 500})
    


if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=9023)
