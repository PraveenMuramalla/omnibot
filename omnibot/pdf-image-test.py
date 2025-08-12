import os
from pdf2image import convert_from_path
from PIL import Image
import io
import base64

def encode_pil_image(pil_image):
    """Convert PIL Image to base64 encoding"""
    # Create a bytes buffer
    buffered = io.BytesIO()

    print("PIL", pil_image)

    # Save the image to the buffer in PNG format
    pil_image.save(buffered, format="PNG")

    # Get the byte data and encode it in base64
    img_str = base64.b64encode(buffered.getvalue()).decode('utf-8')

    #print('encoded', img_str)

    return img_str

def pdf_to_images(pdf_path):
    try:

        # Convert PDF to images
        # Setting use_pdftocairo=True is generally faster than using poppler directly
        images = convert_from_path(
            pdf_path,
            dpi=150,  # Adjust DPI as needed for quality/size trade-off
            use_pdftocairo=True,
            strict=False
        )
        
        # images is now a list of PIL Image objects
        # You can work with them directly in memory
        return images
        
    except Exception as e:
        print(f"Error converting PDF: {str(e)}")
        return None

# Example usage:
import sys
pdf_path = sys.argv[1]

image_list = pdf_to_images(pdf_path)

import openai
import base64
import time

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url='https://api.cborg.lbl.gov'
)

start = time.time()

def image_to_markdown(image):

    print("Processing...")

    response = client.chat.completions.create(
        model="lbl/qwen-vision",
        messages = [
            {
                "role": "system",
                "content": "You are an AI specialized in recognizing and extracting text from images. Your mission is to analyze the image document and generate the result in QwenVL Document Parser HTML format using specified tags while maintaining user privacy and data integrity."
            },
            {
                "role": "user",
                "content": [
#                [
#                    {
#                       "type": "text",
#                       "text": """Read and transcribe the image into HTML, according to the following instructions:
#    - Use background colors "red", "green", "yellow", "blue" instead of hex codes
#    - Pay extra attention to tables with merged cells and be sure to set the colspan attribute accordingly.
#    - Use LaTeX for any embedded mathematical equations, enclosed in <math> ... </math>.
#    - Include any footnotes in the transcript.
#    - Do not include headers, footers and page numbers.
#    - Only provide the HTML output without any extra commentary about this task.
#    """
#                       "text": """Read and transcribe the image into HTML, according to the following instructions:
#    - Use Markdown for headings, formatting, tables, etc.
#    - When transcribing tables, if the background color of a table cell has a non-white color (red, green, blue or yellow), then put the color name in parentheses after the cell data, e.g. if a table cell has a green background color and contains the text "ABC" then the transcript of that cell data should be "ABC (green)".
#    - Pay extra attention to tables with merged cells and unmerge them correctly in the Markdown transcript.
#    - When transcribing text, if the text has been highlighted with a background color that is not white, put the color name in parenthesis after the text, e.g. if the text "+" is highlighted in green, the transcript should show "+ (green)".
#    - Use LaTeX for any embedded mathematical equations, enclosed in $$ ... $$.
#    - Use placeholder image references for any figures or pictures within the image.
#    - Include any footnotes in the transcript.
#    - Do not include headers, footers and page numbers.
#    - Only provide the Markdown output without any extra commentary about this task.
#   """
#                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": "data:image/png;base64," + encode_pil_image(image)
                        }
                    },
                    {
                        "type": "text",
                        "text": "QwenVL HTML"
                    }
                ]
            }
        ],
        stream=False
    )

    # @todo iterate on any images here...

    print(response.choices[0].message.content)

    return response.choices[0].message.content


from concurrent.futures import ThreadPoolExecutor

def process_image(i):
    return image_to_markdown(i)

markdown = []

with ThreadPoolExecutor(max_workers=1) as executor:
    # Map the process_image function to each item in image_list
    results = list(executor.map(process_image, image_list))

# Concatenate all results into markdown
markdown = ''.join(results)

with open(pdf_path + ".converted.md", "w") as fp:
    fp.write(markdown)

