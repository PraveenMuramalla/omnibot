import os
import sys
import openai
import json
import base64
import requests
import time

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url='https://api-local.cborg.lbl.gov'
)

# Get all PDF files in the directory
pdf_files = []

if sys.argv[1]:
    datadir = "./data/" + sys.argv[1]
else:
    datadir = "./data"

# Walk through the directory
for root, dirs, files in os.walk(datadir):
    for file in files:
        if file.lower().endswith('.pdf'):
            # Construct the full file path
            pdf_files.append(os.path.join(root, file))

# Iterate over each PDF file
i = 0

reprocess = False

def read_pdf(file):
    with open(file, "rb") as fp:
        return "data:application/pdf;base64," + base64.b64encode(fp.read()).decode("utf-8")

for pdf_file in pdf_files:

    status_file = pdf_file + '.status'

    if reprocess and os.path.exists(status_file):
        print("Removing status file to reprocess conversion...", status_file)
        os.unlink(status_file)

    if os.path.exists(status_file):
        with open(status_file, 'r') as fp:
            data = json.load(fp)
            if 'status_url' not in data:
                print("Removing invalid status file", status_file)
                os.unlink(status_file)

    if not os.path.exists(status_file):

        print("Processing...", pdf_file)

        response = client.chat.completions.create(
            model="lbl/cborg-pdfbot",
            messages = [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": ""
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": read_pdf(pdf_file)
                            }
                        }
                    ]
                }
            ],
            stream=True
        )

        if isinstance(response, openai.Stream):
            answer = ''
            for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    answer = answer + chunk.choices[0].delta.content
            result = json.loads(answer)

        with open(f"{pdf_file}.status", 'w') as fp:
            json.dump(result, fp)

        time.sleep(10)
        #if i == 10:
        #    break
        #i += 1

    if os.path.exists(status_file):
        with open(status_file, 'r') as fp:
            data = json.load(fp)
        
        if data['status'] == 'pending' or data['status'] == 'processing':

            max_retries = 30
            retries = 0

            while retries < max_retries:
                try:
                    print("Fetching", data['status_url'])
                    response = requests.get(data['status_url'])
                    response.raise_for_status()  # Raise an exception for bad status codes (4xx or 5xx)
                    response_json = response.json()
                    if 'error' in response_json:
                        print("ERROR: ", pdf_file, response_json['error'])
                        break
                    else:
                        if response_json['status'] == 'success':
                            with open(pdf_file + '.md', 'w') as fp:
                                print("Converted:", pdf_file)
                                fp.write(response_json['markdown'])
                                with open(status_file, 'w') as fp:
                                    json.dump(response_json, fp)
                                break  # Exit the loop on success
                        else:
                            print("Job not completed yet:", response_json)
                except Exception as e:
                    print(f"Request failed: {e}", e)
                    pass
                retries += 1
                time.sleep(10)

