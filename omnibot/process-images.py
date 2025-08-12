import requests
import base64
import hashlib
import os
import sys
import json
import re
import openai

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url="https://api-local.cborg.lbl.gov"
)

def get_image_description(url, cache_dir="imgdes"):
    # Create cache directory if it doesn't exist
    if not os.path.exists(cache_dir):
        os.makedirs(cache_dir)
    
    # Download the image from the URL
    image_url = url
    image_response = requests.get(image_url)
    
    # Check if the request was successful
    if image_response.status_code != 200:
        return f"Failed to retrieve image from URL: {url}, status code: {image_response.status_code}"
    
    # Calculate MD5 hash of the image data
    image_hash = hashlib.md5(image_response.content).hexdigest()
    cache_file_path = os.path.join(cache_dir, f"{image_hash}.json")
    
    # Check if we have a cached result
    if os.path.exists(cache_file_path):
        try:
            with open(cache_file_path, 'r') as f:
                cached_data = json.load(f)
                return cached_data["description"]
        except Exception as e:
            print(f"Error reading cache: {e}")
            # Continue with API call if cache read fails
    
    # Encode the image data to base64
    image_data = base64.b64encode(image_response.content).decode('utf-8')
    
    # Make API call if no cache hit
    # @todo upgrade this function to be robust against network failures
    # @todo change prompt to be a comprehensive image description
    max_attempts = 3
    for attempt in range(max_attempts):
        try:
            response = client.chat.completions.create(
                model="lbl/cborg-chat",
                        messages=[
                    {
                        "role": "user",
                        "content": [
                                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}},
                                    {"type": "text", "text": "Write detailed description of this image such that the output text conveys substantially the same information in textual form. Only output the description without any additional commentary about the task."}
                        ]
                    }
                ],
                temperature=0.0,
                stream=False,
                timeout=600
            )
            description = response.choices[0].message.content
            break  # Exit loop if request is successful
        except Exception as e:
            print(f"Attempt {attempt+1} failed: {e}")
            if attempt == max_attempts - 1:
                raise  # Re-raise exception after all attempts fail
    
    # Cache the result
    try:
        with open(cache_file_path, 'w') as f:
            json.dump({
                "url": url,
                "hash": image_hash,
                "description": description
            }, f)
    except Exception as e:
        print(f"Error writing to cache: {e}")
    
    return description

def add_image_descriptions(filename):
    """
    Opens a markdown file, adds image descriptions as alt text for all images,
    and saves the result to a new file with '.imgdes.md' suffix.
    
    Args:
        filename (str): Path to the markdown file
    """
    # Check if file exists
    if not os.path.exists(filename):
        raise FileNotFoundError(f"File not found: {filename}")
    
    # Read the markdown file
    with open(filename, 'r', encoding='utf-8') as file:
        content = file.read()
    
    # Regular expression to find markdown images
    # Captures: ![alt text](url "optional title")
    image_pattern = r'!\[(.*?)\]\((.*?)(?:\s+"(.*?)")?\)'
    
    def replace_image(match):
        alt_text = match.group(1)
        url = match.group(2)
        title = match.group(3) or ""
        
        # Get image description using the provided function
        description = get_image_description(url)

        description = description.replace("\n", " ").replace('"', "'")

        print("Description of", url, description)

        if description is None:
            print("Unable to convert all images... giving up.")
            return
        
        # If alt text is empty, use the description as alt text
        if not alt_text:
            alt_text = description
        
        description_quoted = description.replace('"', "'").strip()

        # Format with description as title
        return f'![{alt_text}]({url} "{description_quoted}")'
    
    # Replace all images in the content
    modified_content = re.sub(image_pattern, replace_image, content)
    
    # Create output filename
    base, ext = os.path.splitext(filename)
    output_filename = f"{base}.imgdes{ext}"
    
    # Write the modified content to the new file
    with open(output_filename, 'w', encoding='utf-8') as file:
        file.write(modified_content)
    
    print(f"Processed images in {filename} and saved to {output_filename}")

# Example usage:
# add_image_descriptions("example.md")

data_dir = "./data"
if len(sys.argv) > 1:
    data_dir = os.path.join(data_dir, sys.argv[1])
md_files = []

# Walk through the directory
for root, dirs, files in os.walk(data_dir):
    for file in files:
        if file.lower().endswith('.pdf.md'):
            md_files.append(os.path.join(root, file))

# Iterate over each PDF file
i = 0

reprocess = False

for input_file in md_files:
    # Get the base file name
    base_name = os.path.splitext(input_file)[0]
    output_file = f"{base_name}.imgdes.md"
    
    # Process if we're forcing reprocessing or if the output file doesn't exist yet
    if reprocess or not os.path.exists(output_file):
        add_image_descriptions(input_file)

