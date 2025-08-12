## Omnibot

Collection of python scripts for implementing CAG-based chatbots from LBNL content.

Supported / required content types:

- PDFs on Google Drive (works, but links to page numbers don't work due to Google issues)
- Wordpress Websites (works)
- Commons Spaces (sort of works, but has some issues due to some URLs not being structured properly)
- 3rd party websites (use with caution to avoid over-indexing)

Not working yet but needed:

- Google Docs / Slides / Sheets (not tested yet)
- Private commons spaces (might work after browser login)

## Known Issues / Todo

- Need more testing for accessing private content (Google Docs, Private Commons Spaces)
- Need to implement logic to handle when page content changes, without needing a full re-run
- Gemini-Flash model can sometimes misbehave, should try this with GPT 4.1-Mini and GPT 4.1-Nano
- May need to build a "router" bot on top to send queries to the correct "expert"
- Crawl4AI sometimes failes to automate the browser and gets stuck
- Crawl4AI generally seems like its not a very mature tool - there might be better web scrapers out there
- It would be nice if PDFs on Google Drive could support deep-links to page numbers. It seems to not work currently
- Code could be better organized

## Ideas / Suggestions

- Compare results with RAG for better speed
- Can content be trained into a fine-tuned model instead?

## Installing

```
python -m venv env
source env/bin/activate
pip install -r requirements.txt
```

## Crawler configurations

Install the Chromium browser (Mac)

1. Login with LDAP - browser context will be saved to ./browser-data

```
cd omnibot
./scripts/ldap-browser-auth.sh
```

2. Run crawler from config file:

```
python ./omnibot/crawler.py ./bots/source-file.json
```

This will put content in ./data

@TODO: Implement re-crawling logic to detect when pages change

3. Convert content from PDF to Markdown

This will convert *all* PDFs in ./data to markdown

```
python ./omnibot/convert-pdfbot.py
```

4. Process page content

This will extract page meta data such as title, URL, etc

```
python ./omnibot/process-content.py
```

5. Process image descriptions

This will replace images in the Markdown sources with text descriptions using a vision model.

```
python ./omnibot/process-imgdes.py
```

6. Process text compression

This will compress the content using LLM-based abbreviation compression

```
python ./omnibot/process-compress.py
```

7. Build the context file

```
python ./omnibot/collect ./bots/mybot.json
```

This will build the context file from source material.

## Running the chatbot (testing)

1. Start the chatbot backend:

```
cd chat
python ./omnibot.py
```

2. Run frontend

```
cd chat
python -i test.py
```

You can ask the chatbot questions interactively using the ask() function on the Python REPL

Once the chatbot is running well it can be built into a Docker container and deployed to CBorg Chat.

