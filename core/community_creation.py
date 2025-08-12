import os
import json
import random
import openai
from openai import OpenAI
from .validate_community_city import fetch_community_info
# from env_vars import OPENAI_API_KEY
import sys

# Debug: Print Python search paths
# print("Python search paths:", sys.path)
from env_vars import OPENAI_API_KEY

openai_api_key = OPENAI_API_KEY

client = OpenAI(api_key=openai_api_key)

def create_community_rules_creation_from_model(system_prompt,community_name, community_city):
    random.seed(42)
    # print(f"input ###v {community_name}")

    messages = [{"role": "system", "content": system_prompt}, 
                # {"role": "user", "content": f"Community_Name is:  {community_name} and  City is :{community_city}"}
                {"role": "user", "content": f"Provide the community overview in JSON format, as described in the system prompt. And Community_Name is:  {community_name} and  City is :{community_city}"}
                ]

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        # max_tokens=250,
        response_format={ "type": "json_object" },
        # response_format="json_object",
        temperature=0.1
    )

    result = response.choices[0].message.content

    return result


def create_community_rules_creation_from_document(system_prompt,community_text):
    random.seed(42)
    # print(f"input ###v {community_name}")

    messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": f"community text information is:  {community_text}"}]

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        # max_tokens=250,
        # response_format={ "type": "json_object" },
        temperature=0.1
    )

    result = response.choices[0].message.content

    return result

def create_community_from_old_and_new_data_comparison(system_prompt, new_rules, old_rules ):
    random.seed(42)
    # print(f"input ###v {community_name}")

    messages = [{"role": "system", "content": system_prompt}, 
                {"role": "user", "content": f"Provide the final rules after comparison in JSON format, as described in the system prompt. And newly generated rules are:  {new_rules} and  old rules are :{old_rules}"}
                ]

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        # max_tokens=250,
        # response_format={ "type": "json_object" },
        temperature=0.1
    )

    result = response.choices[0].message.content

    return result



def create_community_with_external_data(system_prompt, community_name, community_city):
    """Generate a community overview using LLM with external data from Google Custom Search."""
    print("create_community_with_external_data==========getting called")
    # Fetch real-time community information
    community_info = fetch_community_info(community_name, community_city)
    print("community_info====================>", community_info)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Based on the following latest search results, provide an overview of {community_name} in {community_city}:\n\n{community_info}"}
    ]

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.1
    )

    return response.choices[0].message.content


def create_community_rules_with_external_data(system_prompt, community_name, community_city):
    """Generate a community overview using LLM with external data from Google Custom Search."""
    print("create_community_rules_with_external_data==========getting called")
    # Fetch real-time community information
    community_info = fetch_community_info(community_name, community_city)
    print("community_rules_info====================>", community_info)

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Based on the following latest search results, provide the rules and regulations of {community_name} in {community_city}:\n\n{community_info}"}
    ]

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.1
    )

    return response.choices[0].message.content