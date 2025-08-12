import requests
import base64
import hashlib
import os
import json
import re
import openai

import util

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url="https://api-local.cborg.lbl.gov"
)

def process_content(file):

    filename = os.path.basename(file)

    metadata = None
    with open(os.path.dirname(input_file) + '/metadata.json', 'r') as fp:
        metadata = json.load(fp)

    with open(file, 'r') as fp:
        content = fp.read()

    if 'metadata' in metadata and 'title' in metadata['metadata']:
        title = metadata['metadata']['title']
    else:
        title = 'Untitled'

    if 'url' in metadata:
        url = metadata['url']
    if 'view' in metadata: # handle case of a drive file download
        url = metadata['view']
        metadata['metadata'] = {
            'title': metadata['title']
        }

    content_expanded = [
        '[[ * Start of Webpage: URL="%s" * ]]' % (
            url.replace('"', "'")),
        json.dumps(metadata['metadata'], indent=4),
        content,
        '[[ * End of Webpage * ]]'
    ]

    corrected_title = util.extract_json_from_string(
        util.ask("The following is the contents of a document or web page. Read the content and then think step-by-step about the following question: Based on the information provided, what is the most appropriate 'title' for the content? Explain your reasoning and then return the final aanswer as a JSON formatted dictionary with the format { 'title': str }, with the value 'Untitled' if you cannot determine a title.\n" + "\n".join(content_expanded))
    )

    title = corrected_title['title']

    print("Corrected Title", title)

    publication_date = util.extract_json_from_string(
        util.ask("The following is the contents of a document or web page. Read the content and then think step-by-step about the following question: Based on the information provided, what is the most recent publication date or 'last updated' date of the content? Explain your reasoning and then return the final aanswer as a JSON formatted dictionary with the format { 'date': 'YYYY-MM-DD' }, with the value 'Unknown' if you cannot determine the date.\n" + "\n".join(content_expanded))
    )

    if publication_date is None:
        publication_date = {'date': 'Unknown'}

    print('Last Updated / Publication Date', publication_date)

    if 'url' in metadata:
        content_range = util.extract_json_from_string(
            util.ask("The following is the contents of a web page, with line numbers added to the text. Read the web page and then think step-by-step about the following question: Based on the information provided, what is the range of line numbers that corresponds to the 'main content' of the page (e.g. excluding headers, sidebars and footers)? Explain your reasoning and then return the final aanswer as a JSON formatted dictionary with the format { 'start': int, 'end': int }, with the value 'Unknown' if you cannot determine the start or ending line numbers.\n\n" + util.add_line_numbers(content))
        )
    else:
        content_range = None

    print('Main Content Range:', content_range, len(content.split("\n")))

    if content_range is None or (content_range['start'] == 'Unknown' and content_range['end'] == 'Unknown'):
        content_main = content

    elif content_range['start'] == 'Unknown' and content_range['end'] != 'Unknown':
        content_main = "\n".join(content.split("\n")[0:content_range['end']])

    elif content_range['start'] != 'Unknown' and content_range['end'] == 'Unknown':
        content_main = "\n".join(content.split("\n")[content_range['start']:])

    elif content_range['start'] != 'Unknown' and content_range['end'] != 'Unknown':
        content_main = "\n".join(content.split("\n")[content_range['start']:content_range['end']])

    content_final = [
        '[[ * Start of Webpage: Title="%s" Date=%s URL="%s" * ]]' % (title.replace('"', "'"), publication_date['date'], url.replace('"', "'")),
        content_main,
        '[[ * End of Webpage * ]]'
    ]

    return "\n".join(content_final)

md_files = []

# Walk through the directory
for root, dirs, files in os.walk("./data"):
    for file in files:
        if file.lower().endswith('.pdf.imgdes.md'):
            md_files.append(os.path.join(root, file))

# Iterate over each PDF file
i = 0

reprocess = False

for input_file in md_files:

    # Get the base file name
    base_name = os.path.splitext(input_file)[0]
    output_file = f"{base_name}.final.md"
    
    # Process if we're forcing reprocessing or if the output file doesn't exist yet
    if reprocess or not os.path.exists(output_file):
        with open(output_file, 'w') as fp:
            fp.write(process_content(input_file))

