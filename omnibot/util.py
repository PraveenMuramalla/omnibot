import re
import os
import json

from datetime import datetime
from datetime import date
import pytz
from dateutil import parser

from crawl4ai.deep_crawling.filters import URLFilter

def url_to_pathname(url):
    # Remove the protocol (http, https, ftp, etc.)
    pathname = re.sub(r'^\w+://', '', url)
    # Replace dots with underscores
    pathname = pathname.replace('.', '_')
    return pathname

def load_metadata(url):
    """
    Check if a metadata file exists for given URL and load its JSON content if it does.
    
    Args:
        url (str): URL to check
        
    Returns:
        dict or None: The loaded JSON data if file exists, None otherwise
    """
    file_path = "./data/" + url_to_pathname(url) + "/metadata.json"

    if os.path.isfile(file_path):
        try:
            with open(file_path, 'r') as file:
                data = json.load(file)
            return data
        except json.JSONDecodeError:
            return None
        except Exception as e:
            return None
    else:
        return None

def days_ago(date_string):
    try:
        # First try to parse with dateutil which is more flexible with formats
        past_date = parser.parse(date_string)
        
        # If the parsed date doesn't have timezone info but the string contains timezone
        if past_date.tzinfo is None and any(tz in date_string for tz in ["GMT", "UTC", "+", "-"]):
            # Try parsing again with the standard format
            try:
                # This handles "Mon, 17 Mar 2025 21:19:02 GMT" format
                if "GMT" in date_string:
                    past_date = datetime.strptime(date_string, "%a, %d %b %Y %H:%M:%S GMT")
                    past_date = pytz.timezone("GMT").localize(past_date)
                # Add more format handlers if needed
            except ValueError:
                pass  # Fall back to the dateutil parsed date
    except ValueError:
        return "Unable to parse the date string"
    
    # Get current date with timezone awareness
    current_date = datetime.now(pytz.UTC)
    
    # If past_date has no timezone, assume it's in UTC
    if past_date.tzinfo is None:
        past_date = pytz.UTC.localize(past_date)
    
    # Calculate the difference in days
    delta = current_date - past_date
    days_difference = delta.days

    return days_difference

class InCacheFilter(URLFilter):

    # Regex for fast domain extraction
    _DOMAIN_REGEX = re.compile(r"://([^/]+)")

    def __init__(
        self,
    ):
        super().__init__()

    def apply(self, url: str) -> bool:

        metadata = load_metadata(url)

        if metadata is not None:
            if 'date' in metadata['headers']:
                if days_ago(metadata['headers']['date']) > 7:
                    print("Re-fetching:", url)
                    return True
                else:
                    print("Skip already fetched", url)
                    return False
        else:
            print("New fetch", url)
            return True

def extract_json_from_string(text):
    """
    Extracts JSON content from a string, removing any markdown fencing if present.
    Attempts to fix common JSON formatting issues before parsing.
    Returns the JSON object or None if no JSON is found.
    """
    import re
    import json

    # First try to extract JSON from markdown code blocks
    json_pattern = r'```json\s*(.*?)\s*```'
    match = re.search(json_pattern, text, re.DOTALL)

    if match:
        json_str = match.group(1).strip()
    else:
        # Try to find anything that looks like a JSON object
        json_like_pattern = r'\{.*\}'
        match = re.search(json_like_pattern, text, re.DOTALL)
        if match:
            json_str = match.group(0)
        else:
            return None
    
    # Try parsing the JSON as-is first
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        # If direct parsing fails, try to fix the JSON
        try:
            fixed_json = repair_json_structure(json_str)
            return json.loads(fixed_json)
        except Exception:
            return None

def repair_json_structure(json_str):
    """
    Repairs common JSON formatting issues, especially unterminated strings.
    Uses the tab structure to determine field boundaries.
    """
    lines = json_str.split('\n')
    result_lines = []
    in_string = False
    
    for i, line in enumerate(lines):
        # Skip empty lines
        if not line.strip():
            continue
            
        # Process line character by character to handle quotes properly
        processed_line = ""
        escape_next = False
        
        for char in line:
            if escape_next:
                processed_line += char
                escape_next = False
                continue
                
            if char == '\\':
                processed_line += char
                escape_next = True
                continue
            
            if char == '"' and not escape_next:
                in_string = not in_string
                
            processed_line += char
        
        # Handle unterminated strings at end of line
        if in_string:
            # Close the string if it's open at the end of a line
            processed_line += '"'
            in_string = False
            
            # If this isn't the last line, we need a comma if it doesn't already have one
            if i < len(lines) - 1 and not processed_line.rstrip().endswith(','):
                next_non_empty = next((l for l in lines[i+1:] if l.strip()), None)
                # Only add comma if the next line isn't a closing bracket
                if next_non_empty and not next_non_empty.strip() in [']}', ']', '}']:
                    processed_line += ','
        
        # Properly handle escaping of quotes within string values
        if ':' in processed_line:
            key_part, value_part = processed_line.split(':', 1)
            
            # Make sure value part properly escapes quotes within strings
            if '"' in value_part and value_part.count('"') >= 2:
                first_quote = value_part.find('"')
                last_quote = value_part.rfind('"')
                
                if first_quote != last_quote:
                    # Extract the string content
                    string_content = value_part[first_quote+1:last_quote]
                    # Escape any unescaped quotes
                    string_content = string_content.replace('\\"', '\\TEMP')
                    string_content = string_content.replace('"', '\\"')
                    string_content = string_content.replace('\\TEMP', '\\"')
                    
                    # Reconstruct the value
                    processed_line = key_part + ':' + value_part[:first_quote+1] + string_content + value_part[last_quote:]
        
        result_lines.append(processed_line)
    
    return '\n'.join(result_lines)

def add_line_numbers(input_string, start=1, offset=0, max=None):
    lines = input_string.split('\n')[offset:(None if max is None else offset+max)]
    numbered_lines = [f"{i+start}: {line}" for i, line in enumerate(lines)]
    return '\n'.join(numbered_lines)

import openai

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url="https://api-local.cborg.lbl.gov"
)

import time

def ask(prompt, model='google/gemini-flash', system=None, retries=10, debug=False):

    global client

    messages = []

    if system is not None:
        messages.append({
            "role": "system",
            "content": system
        })

    messages.append(
        {
            "role": "user",
            "content": prompt
        }
    )

    n = 0

    while True:

        options = {
            "model": model,
            "messages": messages,
            "temperature": 0.0,
            "stream": True,
            "timeout": 1200
        }

        if model.startswith('google'):
            del options['frequency_penalty'] # not supported by google gemini

        try:
            # Make API call if no cache hit
            response = client.chat.completions.create(**options)

            i = 0

            # assemble streaming bits
            content = []

            i = 1
            for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    content.append(chunk.choices[0].delta.content)
                    if debug:
                        print(chunk.choices[0].delta.content, end='')
                if not debug and i % 100 == 0:
                    print('.')
                i += 1

            if debug: # force line break at end
                print("\n", end="")

            return ''.join(content)

        except Exception as e:
            if n < retries:
                print(f"ask() ERROR({n}/{retries}): ", str(e))
                time.sleep(max(1, n*5))
                n += 1
            else:
                raise e
            
