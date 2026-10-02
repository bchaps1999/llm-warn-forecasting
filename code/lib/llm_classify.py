"""LLM helpers for classifying WARN notices into NAICS sectors via OpenRouter.

Builds batch prompts, calls the OpenRouter chat-completions API, validates and
parses the returned probability distributions, maps industry names to NAICS
codes, and computes accuracy metrics. Imported by the scripts in
code/build/classify/ (tune_model, test_model, try_model, apply_model).

Inputs: .env at the repository root (OPENROUTER_API_KEY, read at import);
  optional prompt file code/build/classify/classification_prompt.txt (used only
  when no prompt template is passed; that file does not currently exist).
Outputs: none (no files written).
Network / cost: get_openrouter_batch_prediction() and classify_batch() make
  PAID OpenRouter API calls; get_openrouter_credits() and
  get_model_pricing_from_api() query the OpenRouter API. Importing makes no calls.
"""

import os
import pandas as pd
from dotenv import load_dotenv
import project
import requests
from collections import Counter
import json
import time
import re

# Load environment variables
load_dotenv(project.path(".env"))

# OpenRouter API configuration
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY')
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Model pricing fallback (as of January 2025)
MODEL_PRICING = {
    'google/gemini-2.5-flash-lite-preview-09-2025': {
        'input': 0.10,
        'output': 0.40
    },
    'x-ai/grok-4-fast': {
        'input': 0.50,
        'output': 1.50
    },
    'openai/gpt-5.0-nano': {
        'input': 0.20,
        'output': 0.80
    }
}

# NAICS 2-digit code mapping
NAICS_CODES = {
    "11": "Agriculture, Forestry, Fishing and Hunting",
    "21": "Mining, Quarrying, and Oil and Gas Extraction",
    "22": "Utilities",
    "23": "Construction",
    "31-33": "Manufacturing",
    "42": "Wholesale Trade",
    "44-45": "Retail Trade",
    "48-49": "Transportation and Warehousing",
    "51": "Information",
    "52": "Finance and Insurance",
    "53": "Real Estate and Rental and Leasing",
    "54": "Professional, Scientific, and Technical Services",
    "55": "Management of Companies and Enterprises",
    "56": "Administrative and Support and Waste Management and Remediation Services",
    "61": "Educational Services",
    "62": "Health Care and Social Assistance",
    "71": "Arts, Entertainment, and Recreation",
    "72": "Accommodation and Food Services",
    "81": "Other Services (except Public Administration)",
    "92": "Public Administration (not covered in economic census)"
}

def get_openrouter_credits():
    """Fetch current credit balance and usage from OpenRouter API"""
    try:
        response = requests.get(
            f"{OPENROUTER_BASE_URL}/auth/key",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            timeout=10
        )
        response.raise_for_status()
        key_data = response.json()

        data = key_data.get('data', {})
        return {
            'limit': data.get('limit'),
            'limit_remaining': data.get('limit_remaining'),
            'usage': data.get('usage'),
            'usage_daily': data.get('usage_daily'),
            'usage_monthly': data.get('usage_monthly'),
            'is_free_tier': data.get('is_free_tier', False)
        }
    except Exception as e:
        print(f"Warning: Could not fetch credit info from API: {e}")
        return None

def get_model_pricing_from_api(model_name):
    """Fetch current pricing for a model from OpenRouter API"""
    try:
        base_model_name = model_name.split(':')[0]
        response = requests.get(f"{OPENROUTER_BASE_URL}/models", timeout=10)
        response.raise_for_status()
        models_data = response.json()

        for model in models_data.get('data', []):
            if model.get('id') == base_model_name:
                pricing = model.get('pricing', {})
                return {
                    'input': float(pricing.get('prompt', 0)) * 1_000_000,
                    'output': float(pricing.get('completion', 0)) * 1_000_000
                }

        return None
    except Exception as e:
        return None

def load_prompt_template():
    """Load the classification prompt template from file"""
    prompt_path = project.path("code", "build", "classify", "classification_prompt.txt")
    with open(prompt_path, 'r') as f:
        return f.read()

def create_batch_classification_prompt(notice_batch, columns_to_include, prompt_template=None, system_prompt_prefix="/no_think "):
    """Create a prompt for classifying multiple notices at once"""
    if prompt_template is None:
        prompt_template = load_prompt_template()

    batch_info = ""
    for idx, (_, notice) in enumerate(notice_batch):
        batch_info += f"\n=== NOTICE {idx + 1} ===\n"
        for col in columns_to_include:
            if col in notice.index and pd.notna(notice[col]):
                batch_info += f"- {col}: {notice[col]}\n"

    batch_prompt = prompt_template.replace(
        "COMPANY INFORMATION:\n{company_info}",
        f"MULTIPLE COMPANIES TO CLASSIFY (Classify each independently):\n{batch_info}"
    )

    # Just update to specify the number of notices - let the prompt template define the format
    batch_prompt = batch_prompt.replace(
        "YOUR RESPONSE (JSON format with naics_code field):",
        f"YOUR RESPONSE (JSON array with {len(notice_batch)} classifications):"
    )

    # Add system prompt prefix (e.g., /no_think to disable thinking)
    if system_prompt_prefix:
        batch_prompt = system_prompt_prefix + batch_prompt

    return batch_prompt

def estimate_tokens(text):
    """Estimate token count using simple character-based approximation (fallback only)"""
    # Simple approximation: ~4 characters per token on average
    return len(text) // 4

def validate_classifications(classifications, batch_size, naics_codes_list):
    """
    Validate that the model output meets expected format requirements.
    Supports both list format [notice_num, industry, confidence] and dict formats.
    
    Returns: (is_valid, error_message)
    """
    if not classifications:
        return False, "No classifications in response"
    
    if len(classifications) != batch_size:
        return False, f"Expected {batch_size} classifications, got {len(classifications)}"
    
    for i, item in enumerate(classifications):
        # Check if it's new list format [notice_number, industry, confidence]
        if isinstance(item, list):
            if len(item) != 3:
                return False, f"Classification {i} list format should have 3 elements [notice_num, industry, confidence], got {len(item)}"
            
            try:
                notice_num, industry_name, confidence = item
                
                # Validate types
                if not isinstance(notice_num, (int, float)):
                    return False, f"Classification {i} notice_number should be numeric"
                if not isinstance(industry_name, str) or not industry_name:
                    return False, f"Classification {i} industry_name should be non-empty string"
                
                conf_val = float(confidence)
                if conf_val < 0 or conf_val > 1:
                    return False, f"Classification {i} confidence {conf_val} out of range [0, 1]"
                    
            except (TypeError, ValueError) as e:
                return False, f"Classification {i} list format validation error: {e}"
                
        # Dict format (legacy support)
        elif isinstance(item, dict):
            if 'notice_number' not in item:
                return False, f"Classification {i} missing 'notice_number' field"
            
            # Check for either probabilities or industry field
            has_probabilities = 'probabilities' in item
            has_industry = 'industry' in item
            
            if not has_probabilities and not has_industry:
                return False, f"Classification {i} has neither 'probabilities' nor 'industry' field"
            
            # Validate probabilities format if present
            if has_probabilities:
                prob_array = item['probabilities']
                
                if len(prob_array) != 20:
                    return False, f"Classification {i} has {len(prob_array)} probabilities, expected 20"
                
                try:
                    prob_values = [float(p) for p in prob_array]
                except (TypeError, ValueError):
                    return False, f"Classification {i} contains non-numeric probability values"
                
                if any(p < 0 for p in prob_values):
                    return False, f"Classification {i} contains negative probability values"
                
                total = sum(prob_values)
                if total == 0:
                    return False, f"Classification {i} probabilities sum to zero (cannot normalize)"
            
            # Validate industry format if present
            if has_industry:
                industry_name = item.get('industry', '')
                confidence = item.get('confidence', None)
                
                if not industry_name:
                    return False, f"Classification {i} has empty 'industry' field"
                
                if confidence is None:
                    return False, f"Classification {i} missing 'confidence' field"
                
                try:
                    conf_val = float(confidence)
                    if conf_val < 0 or conf_val > 1:
                        return False, f"Classification {i} confidence {conf_val} out of range [0, 1]"
                except (TypeError, ValueError):
                    return False, f"Classification {i} has non-numeric confidence value"
        else:
            return False, f"Classification {i} has invalid type {type(item)}, expected list or dict"
    
    return True, None

def get_openrouter_batch_prediction(prompt, batch_size, temperature=1.0, top_p=0.95, model_name='google/gemini-2.5-flash-lite-preview-09-2025:nitro', max_retries=3):
    """Call OpenRouter API for batch prediction"""
    naics_codes_list = list(NAICS_CODES.keys())

    headers = {
        "Authorization": f"Bearer {OPENROUTER_API_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/yourusername/warn-analysis",
        "X-Title": "WARN NAICS Classification"
    }

    data = {
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "top_p": top_p,
        "response_format": {"type": "json_object"},
        "usage": {"include": True}
    }

    # Disable reasoning for models that support it (MiniMax, DeepSeek, etc.)
    if any(keyword in model_name.lower() for keyword in ['minimax', 'deepseek', 'o1', 'o3']):
        data["extra_body"] = {"reasoning": {"enabled": False}}

    # Retry loop for handling transient errors
    for attempt in range(max_retries):
        try:
            response = requests.post(
                f"{OPENROUTER_BASE_URL}/chat/completions",
                headers=headers,
                json=data,
                timeout=300
            )
            response.raise_for_status()
            response_json = response.json()
            break  # Success, exit retry loop
        except requests.exceptions.HTTPError as e:
            if attempt < max_retries - 1:
                print(f"        HTTP error (attempt {attempt + 1}/{max_retries}): {e}, retrying...")
                time.sleep(2 ** attempt)  # Exponential backoff: 1s, 2s, 4s
                continue
            else:
                print(f"        ERROR calling API after {max_retries} attempts: {e}")
                try:
                    error_detail = response.json()
                    print(f"        API Error Details: {error_detail}")
                except:
                    print(f"        Response Text: {response.text[:500]}")
                return {
                    'probability_distributions': [None] * batch_size,
                    'input_tokens': 0,
                    'output_tokens': 0
                }
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                print(f"        Request error (attempt {attempt + 1}/{max_retries}): {e}, retrying...")
                time.sleep(2 ** attempt)
                continue
            else:
                print(f"        ERROR calling API after {max_retries} attempts: {e}")
                return {
                    'probability_distributions': [None] * batch_size,
                    'input_tokens': 0,
                    'output_tokens': 0
                }

    # Parse response with retry on JSON errors
    for parse_attempt in range(max_retries):
        try:
            if 'choices' not in response_json or len(response_json['choices']) == 0:
                if parse_attempt < max_retries - 1:
                    print(f"        No choices in response (attempt {parse_attempt + 1}/{max_retries}), retrying request...")
                    print(f"        [DEBUG] Response JSON keys: {response_json.keys()}")
                    print(f"        [DEBUG] Full response: {response_json}")
                    time.sleep(2 ** parse_attempt)
                    # Retry the entire API call
                    try:
                        response = requests.post(
                            f"{OPENROUTER_BASE_URL}/chat/completions",
                            headers=headers,
                            json=data,
                            timeout=300
                        )
                        response.raise_for_status()
                        response_json = response.json()
                        continue
                    except:
                        pass
                probability_distributions = [None] * batch_size
                input_tokens = 0
                output_tokens = 0
            else:
                content = response_json['choices'][0]['message']['content']

                # Remove <think>...</think> tags if present (some models include thinking despite /no_think)
                content = re.sub(r'<think>.*?</think>', '', content, flags=re.DOTALL)
                content = content.strip()

                # Remove leading markdown artifacts (>, `, etc.) that some models add
                content = content.lstrip('>`\'" \t\n\r')

                try:
                    response_data = json.loads(content)
                except json.JSONDecodeError as e:
                    if parse_attempt < max_retries - 1:
                        print(f"        JSON parse error (attempt {parse_attempt + 1}/{max_retries}): {e}, retrying request...")
                        print(f"        [DEBUG] Raw content (first 500 chars): {content[:500]}")
                        print(f"        [DEBUG] Raw content (last 200 chars): {content[-200:]}")
                        time.sleep(2 ** parse_attempt)
                        # Retry the entire API call
                        try:
                            response = requests.post(
                                f"{OPENROUTER_BASE_URL}/chat/completions",
                                headers=headers,
                                json=data,
                                timeout=300
                            )
                            response.raise_for_status()
                            response_json = response.json()
                            continue
                        except:
                            pass

                    # Last attempt - try to extract JSON
                    start_idx = content.find('{')
                    end_idx = content.rfind('}')
                    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                        json_content = content[start_idx:end_idx+1]
                        response_data = json.loads(json_content)
                    else:
                        raise

                classifications = response_data.get('classifications', [])
                
                # Validate the output format
                is_valid, error_msg = validate_classifications(classifications, batch_size, naics_codes_list)
                
                if not is_valid:
                    if parse_attempt < max_retries - 1:
                        print(f"        [VALIDATION ERROR] (attempt {parse_attempt + 1}/{max_retries}): {error_msg}")
                        print(f"        [DEBUG] response_data: {response_data}")
                        time.sleep(2 ** parse_attempt)
                        # Retry the entire API call
                        try:
                            response = requests.post(
                                f"{OPENROUTER_BASE_URL}/chat/completions",
                                headers=headers,
                                json=data,
                                timeout=300
                            )
                            response.raise_for_status()
                            response_json = response.json()
                            continue
                        except:
                            pass
                    # Last attempt failed validation
                    print(f"        [ERROR] Validation failed after {max_retries} attempts: {error_msg}")
                    probability_distributions = [None] * batch_size
                    usage = response_json.get('usage', {})
                    input_tokens = usage.get('prompt_tokens', estimate_tokens(prompt))
                    output_tokens = usage.get('completion_tokens', estimate_tokens(content) if 'content' in locals() else 0)
                else:
                    # Sort predictions by notice_number (handle both list and dict formats)
                    def get_notice_number(x):
                        if isinstance(x, list) and len(x) >= 1:
                            return x[0]  # First element is notice_number
                        elif isinstance(x, dict):
                            return x.get('notice_number', 0)
                        return 0
                    
                    sorted_predictions = sorted(classifications, key=get_notice_number)

                    probability_distributions = []
                    for i, item in enumerate(sorted_predictions):
                        # Check format: list [notice_num, industry, confidence] or dict
                        if isinstance(item, list) and len(item) == 3:
                            # New format: [notice_number, industry_name, confidence]
                            _, industry_name, confidence = item
                            
                            # Map industry name to NAICS code
                            naics_code = map_industry_to_code(industry_name)
                            
                            if naics_code:
                                # Create probability distribution with high confidence for predicted class
                                prob_dict = {code: (1.0 - confidence) / (len(naics_codes_list) - 1)
                                            for code in naics_codes_list}
                                prob_dict[naics_code] = confidence
                                probability_distributions.append(prob_dict)
                            else:
                                print(f"        [WARNING] Unknown industry name: '{industry_name}'")
                                probability_distributions.append(None)
                                
                        elif isinstance(item, dict):
                            # Old dict formats
                            prob_array = item.get('probabilities', None)

                            if prob_array and len(prob_array) == 20:
                                # Probability array format
                                prob_dict = {code: prob_array[j] for j, code in enumerate(naics_codes_list)}
                                total_prob = sum(prob_dict.values())
                                if total_prob > 0:
                                    prob_dict = {k: v/total_prob for k, v in prob_dict.items()}
                                else:
                                    prob_dict = {k: 1.0/20 for k in naics_codes_list}
                                probability_distributions.append(prob_dict)
                            elif 'industry' in item:
                                # Dict label format: {"industry": "Manufacturing", "confidence": 0.95}
                                industry_name = item.get('industry', '')
                                confidence = item.get('confidence', 0.5)

                                # Map industry name to NAICS code
                                naics_code = map_industry_to_code(industry_name)

                                if naics_code:
                                    # Create probability distribution with high confidence for predicted class
                                    prob_dict = {code: (1.0 - confidence) / (len(naics_codes_list) - 1)
                                                for code in naics_codes_list}
                                    prob_dict[naics_code] = confidence
                                    probability_distributions.append(prob_dict)
                                else:
                                    # Unknown industry name - uniform distribution
                                    print(f"        [WARNING] Unknown industry name: '{industry_name}'")
                                    probability_distributions.append(None)
                            else:
                                # Dict without required fields
                                print(f"        [WARNING] Dict has neither 'probabilities' nor 'industry'")
                                print(f"        [DEBUG] Item keys: {item.keys()}")
                                probability_distributions.append(None)
                        else:
                            # Invalid format
                            print(f"        [WARNING] Invalid classification format")
                            print(f"        [DEBUG] Item type: {type(item)}, Item: {item}")
                            probability_distributions.append(None)
                    
                    usage = response_json.get('usage', {})
                    input_tokens = usage.get('prompt_tokens', estimate_tokens(prompt))
                    output_tokens = usage.get('completion_tokens', estimate_tokens(content))

            # If we got here without errors, break out of retry loop
            break

        except (json.JSONDecodeError, TypeError, KeyError) as e:
            if parse_attempt < max_retries - 1:
                print(f"        Parse error (attempt {parse_attempt + 1}/{max_retries}): {e}, retrying request...")
                if 'content' in locals():
                    print(f"        [DEBUG] Content (first 500 chars): {content[:500]}")
                    print(f"        [DEBUG] Content (last 200 chars): {content[-200:]}")
                time.sleep(2 ** parse_attempt)
                # Retry the entire API call
                try:
                    response = requests.post(
                        f"{OPENROUTER_BASE_URL}/chat/completions",
                        headers=headers,
                        json=data,
                        timeout=300
                    )
                    response.raise_for_status()
                    response_json = response.json()
                    continue
                except:
                    pass

            print(f"        ERROR parsing response after {max_retries} attempts: {e}")
            probability_distributions = [None] * batch_size
            input_tokens = 0
            output_tokens = 0
            break

    return {
        'probability_distributions': probability_distributions,
        'input_tokens': input_tokens,
        'output_tokens': output_tokens
    }

def map_industry_to_code(industry_name):
    """Map industry name to NAICS code for validation. Also handles when a code is passed directly."""
    if not isinstance(industry_name, str):
        return None

    industry_lower = industry_name.lower().strip()
    
    # Check if it's already a NAICS code (e.g., "31-33", "72", "11")
    if industry_lower in NAICS_CODES:
        return industry_lower

    industry_mapping = {
        # Full NAICS names
        'mining': '21',
        'mining, quarrying, and oil and gas extraction': '21',
        'manufacturing': '31-33',
        'retail trade': '44-45',
        'health care and social assistance': '62',
        'accommodation and food services': '72',
        'information': '51',
        'professional and technical services': '54',
        'professional, scientific, and technical services': '54',
        'finance and insurance': '52',
        'educational services': '61',
        'transportation and warehousing': '48-49',
        'construction': '23',
        'agriculture, forestry, fishing, and hunting': '11',
        'agriculture, forestry, fishing and hunting': '11',
        'other services (excl public administration)': '81',
        'other services (except public administration)': '81',
        'other services': '81',
        'real estate rental and leasing': '53',
        'real estate and rental and leasing': '53',
        'administrative and waste services': '56',
        'administrative and support and waste management': '56',
        'administrative and support and waste management and remediation services': '56',
        'wholesale trade': '42',
        'utilities': '22',
        'public administration': '92',
        'management of companies and enterprises': '55',
        'arts, entertainment, and recreation': '71'
    }

    if industry_lower in industry_mapping:
        return industry_mapping[industry_lower]

    for code, name in NAICS_CODES.items():
        if industry_lower in name.lower() or name.lower() in industry_lower:
            return code

    return None

def classify_batch(notice_batch, include_cols, temperature=0.0, top_p=1.0, prompt_template=None, model_name='google/gemini-2.5-flash-lite-preview-09-2025:nitro', system_prompt_prefix="/no_think "):
    """
    Classify a batch of notices using LLM

    Args:
        notice_batch: List of (index, row) tuples from DataFrame.iterrows()
        include_cols: List of column names to include in the prompt
        temperature: Model temperature
        top_p: Nucleus sampling parameter
        prompt_template: Pre-loaded prompt template (optional)
        model_name: OpenRouter model name
        system_prompt_prefix: Prefix to add to prompt (e.g., /no_think to disable thinking)

    Returns:
        List of result dictionaries with predictions and metadata
    """
    try:
        prompt = create_batch_classification_prompt(notice_batch, include_cols, prompt_template=prompt_template, system_prompt_prefix=system_prompt_prefix)

        result = get_openrouter_batch_prediction(
            prompt,
            len(notice_batch),
            temperature=temperature,
            top_p=top_p,
            model_name=model_name
        )

        probability_distributions = result['probability_distributions']
        total_input_tokens = result['input_tokens']
        total_output_tokens = result['output_tokens']

        batch_results = []
        for notice_idx, (_, notice) in enumerate(notice_batch):
            prob_dist = probability_distributions[notice_idx]

            if prob_dist is not None:
                predicted_code = max(prob_dist, key=prob_dist.get)
                confidence = prob_dist[predicted_code]
            else:
                predicted_code = None
                confidence = 0.0

            actual_industry = notice['naics_2digit']
            actual_code = map_industry_to_code(actual_industry) if isinstance(actual_industry, str) else actual_industry

            num_workers = notice.get('number_of_workers', 0)
            if pd.isna(num_workers):
                num_workers = 0
            else:
                num_workers = int(num_workers)

            batch_results.append({
                'id': notice.get('company_name_clean', notice.get('id', notice['company'])),
                'company': notice['company'],
                'actual_code': actual_code,
                'predicted_code': predicted_code,
                'correct': predicted_code == actual_code,
                'input_tokens': total_input_tokens // len(notice_batch),
                'output_tokens': total_output_tokens // len(notice_batch),
                'actual_industry': actual_industry,
                'number_of_workers': num_workers,
                'probability_distribution': prob_dist,
                'confidence': confidence
            })

        return batch_results

    except Exception as e:
        batch_results = []
        for _, notice in notice_batch:
            num_workers = notice.get('number_of_workers', 0)
            if pd.isna(num_workers):
                num_workers = 0
            else:
                num_workers = int(num_workers)

            batch_results.append({
                'id': notice.get('company_name_clean', notice.get('id', notice.get('company', 'unknown'))),
                'company': notice.get('company', 'unknown'),
                'actual_code': None,
                'predicted_code': None,
                'correct': False,
                'input_tokens': 0,
                'output_tokens': 0,
                'number_of_workers': num_workers,
                'probability_distribution': None,
                'confidence': 0.0,
                'error': str(e)
            })

        return batch_results

def calculate_metrics(results, model_name=None):
    """Calculate aggregate metrics from classification results"""
    total = len(results)
    correct = sum(1 for r in results if r['correct'])
    accuracy = (correct / total * 100) if total > 0 else 0

    avg_confidence = sum(r.get('confidence', 0.0) for r in results) / total if total > 0 else 0.0
    avg_confidence_correct = sum(r.get('confidence', 0.0) for r in results if r['correct']) / correct if correct > 0 else 0.0
    avg_confidence_incorrect = sum(r.get('confidence', 0.0) for r in results if not r['correct']) / (total - correct) if (total - correct) > 0 else 0.0

    total_input_tokens = sum(r['input_tokens'] for r in results)
    total_output_tokens = sum(r['output_tokens'] for r in results)

    # Cost calculation
    if model_name:
        pricing = get_model_pricing_from_api(model_name)
        if pricing is None:
            pricing = MODEL_PRICING.get(model_name.split(':')[0], {'input': 0, 'output': 0})
    else:
        pricing = {'input': 0, 'output': 0}

    input_cost = (total_input_tokens / 1_000_000) * pricing['input']
    output_cost = (total_output_tokens / 1_000_000) * pricing['output']
    total_cost = input_cost + output_cost

    predictions = [r['predicted_code'] for r in results]
    actuals = [r['actual_code'] for r in results]

    return {
        'total': total,
        'correct': correct,
        'accuracy': accuracy,
        'avg_confidence': avg_confidence,
        'avg_confidence_correct': avg_confidence_correct,
        'avg_confidence_incorrect': avg_confidence_incorrect,
        'total_input_tokens': total_input_tokens,
        'total_output_tokens': total_output_tokens,
        'avg_input_tokens': total_input_tokens / total if total > 0 else 0,
        'avg_output_tokens': total_output_tokens / total if total > 0 else 0,
        'input_cost': input_cost,
        'output_cost': output_cost,
        'total_cost': total_cost,
        'prediction_distribution': Counter(predictions),
        'actual_distribution': Counter(actuals)
    }
