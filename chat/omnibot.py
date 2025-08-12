import os
import time
import asyncio
import threading
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from starlette.responses import StreamingResponse

import requests
import uvicorn
import urllib3
import re

import json
import queue

from typing import Any, Callable, Awaitable
from functools import wraps
from fastapi import HTTPException

import datetime

DEFAULT_BOT_DEF = {
    'model': 'lbl/cborg-deepthought',
    'system': 'You are a helpful assistant',
    'kbase': 'Extra knowledge',
    'temperature': 0.15
}

# Load each bot definition JSON into a dictionary keyed by the filename without extension,
# and also load the corresponding .system.md content into the 'system' attribute
BOT_DEFS = {}
for f in os.listdir("./bots"):
    if f.lower().endswith(".json"):
        bot_name = os.path.splitext(f)[0]

        # Load JSON definition
        with open(os.path.join("./bots", f), "r") as fp:
            data = json.load(fp)
            bot_cfg = data.get('bot', {})

        # Start with defaults, then override with bot-specific config
        cfg = {**DEFAULT_BOT_DEF, **bot_cfg}

        # If a matching .system.md file exists, load its contents into the 'system' key
        system_md_path = os.path.join("./bots", f"{bot_name}.system.md")
        if os.path.isfile(system_md_path):
            with open(system_md_path, "r") as sm_fp:
                cfg["system"] = sm_fp.read()

        # If a matching .context.compressed.md file exists, load its contents into the 'kbase' key
        context_path = os.path.join("./context", f"{bot_name}.context.compressed.md")
        if os.path.isfile(context_path):
            with open(context_path, "r") as ctx_fp:
                cfg["kbase"] = ctx_fp.read()

        BOT_DEFS[bot_name] = cfg

print(json.dumps(BOT_DEFS, indent=4))

class OmniBot:

    def __init__(self):
        self.proxy_key = os.environ.get('CBORG_API_KEY') if os.environ.get('CBORG_API_KEY') is not None else ''
        self.endpoint = os.environ.get('CBORG_BASE_URL') if os.environ.get('CBORG_BASE_URL') is not None else 'https://api.cborg.lbl.gov'
        self.connection = urllib3.PoolManager(num_pools=20)

    # this must only be called while the lock is acquired by current thread
    def proxy_relay_request(self, method, path, **kwargs):
        print(f"Relay to {self.endpoint}{path}...")
        return self.connection.request(method, 
                f"{self.endpoint}{path}", **kwargs, 
                preload_content=False, decode_content=False,
                timeout=urllib3.Timeout(connect=5, read=180)
                )

    async def read_response_all(self, response):
        return response.data

    # this will unlock the semaphore when completed
    async def read_response_stream(self, request, response, queue):

        buffer = ''
        streaming = True

        try:

            while True:
                if await request.is_disconnected():
                    queue.put("data: [DONE]\n\n")
                    streaming = False
                    print('Client Disconnected')
                    break
                else:
                    chunk = response.read(256, decode_content=False)
                    buffer += chunk.decode("utf-8")
                    lines = re.split('(?<=\n\n)', buffer)
                    for line in lines[:-1]:  # All but the last line
                        queue.put(line)
                        await asyncio.sleep(0.001)
                        #while True:
                        #    if queue.empty() or await request.is_disconnected():
                        #        break
                        #    else:
                        #        await asyncio.sleep(0.01)
                        if line == "data: [DONE]\n\n":
                            streaming = False
                            break
                    if streaming:
                        buffer = lines[-1]  # Keep the last line for the next iteration
                        await asyncio.sleep(0.001)
                    else:
                        #print('STREAM COMPLETED')
                        break

        except asyncio.CancelledError:
            queue.put("data: [DONE]\n\n")
            pass

        except Exception as e:
            queue.put("data: [DONE]\n\n")
            print('ERORR: ' + str(e))

        finally:
            #print('Finally..BYE')
            pass

        #response.drain_conn()
        response.release_conn()

    def nice_format_date(self, date):
        # Define the suffixes for the day of the month
        suffixes = {1: 'st', 2: 'nd', 3: 'rd'}

        # Get the day of the month
        day = date.day

        # Determine the suffix for the day
        if 10 <= day % 100 <= 20:
            suffix = 'th'
        else:
            suffix = suffixes.get(day % 10, 'th')

        # Format the date
        formatted_date = date.strftime(f'%B {day}{suffix}, %Y')
        return formatted_date

    async def handle_request(self, request: Request):

        #today = self.nice_format_date(datetime.date.today())
        #global SYSTEM_MESSAGE
        #SYSTEM_MESSAGE = SYSTEM_MESSAGE.replace('{today}', today)

        method = request.method
        path = request.url.path
        headers = dict(request.headers)

        if 'host' in headers:
            del headers['host']
        if 'authorization' in headers:
            del headers['authorization']
        if 'accept-encoding' in headers:
            del headers['accept-encoding']

        headers['Authorization'] = f"Bearer {self.proxy_key}"
        headers['X-Accel-Buffering'] = "no"
        headers['Accept-Encoding'] = 'identity'

        print(headers)

        try:
            if method == "GET":
                response = self.proxy_relay_request(method, path, headers=headers, fields=dict(request.query_params))
            elif method == "POST":

                body = await request.body()

                if len(body) > 0:
                    body_json = json.loads(body)

                    #if 'model' in body_json:
                    #    body_json['model'] = os.environ.get('CBORG_MODEL')

                    if body_json['model'] in BOT_DEFS:
                        
                        system_prompt = BOT_DEFS[body_json['model']]['system_prompt']
                        #system_prompt = "talk like a pirate."
                        
                        if 'temperature' in BOT_DEFS[body_json['model']]:
                            body_json['temperature'] = BOT_DEFS[body_json['model']]['temperature']
                        else:
                            body_json['temperature'] = 0.15

                        model = BOT_DEFS[body_json['model']]['model']
                        body_json['model'] = model

                        if 'messages' in body_json and len(body_json['messages']) > 0:
                            # insert system message if none exists, or prepend system message if one does exist

                            # Make sure the system message always comes first...
                            def reorder_messages(messages):
                                system_message = None
                                other_messages = []

                                for message in messages:
                                    if message["role"] == "system":
                                        if system_message is not None:
                                            system_message += "\n" + message
                                        else:
                                            system_message = message
                                    else:
                                        other_messages.append(message)

                                if system_message is not None:
                                    return [system_message] + other_messages
                                else:
                                    return messages
                                
                            body_json['messages'] = reorder_messages(body_json['messages'])

                            if 'role' in body_json['messages'][0]:
                                if body_json['messages'][0]['role'] != 'system': # insert system message
                                    body_json['messages'].insert(0, {'role': 'system', 'content': system_prompt})
                                    body = bytes(json.dumps(body_json), encoding='utf-8')
                                    headers['content-length'] = len(body)
                                elif body_json['messages'][0]['role'] == 'system': # override input system message
                                    body_json['messages'][0]['content'] = system_prompt  # CBORG_CHAT_SYSTEM_MESSAGE + ' ' + body_json['messages'][0]['content']
                                    body = bytes(json.dumps(body_json), encoding='utf-8')
                                    headers['content-length'] = len(body)

                response = self.proxy_relay_request(method, path, body=body, headers=headers, fields=dict(request.query_params))
            else:
                # not necessary to unlock the semaphore here, as it was never set.
                return JSONResponse(status_code=405, content={"error": "Method {method} not supported."})

            if response.status == 200:
                if response.headers.get('content-type').startswith('application/json'):

                    data = await self.read_response_all(response) # reads all response data
                    self.read_task = None
                    #response.headers.discard('content-length')
                    print("Pass thru response", response.status, response.headers, response.data)
                    return Response(
                        status_code=response.status,
                        content=data, #json(), # if response.headers.get('content-type').startswith('application/json') else data,
                        headers=dict(response.headers)
                    )
                elif response.headers.get('content-type').startswith('text/event-stream'):
                    stream_queue = queue.Queue(maxsize=1000)
                    read_task = asyncio.create_task(self.read_response_stream(request, response, stream_queue))

                    # note: lock will be released by the streaming generator...
                    return StreamingResponse(
                        self.response_generator(stream_queue, read_task), 
                        headers={"X-Accel-Buffering": "no"},
                        media_type="text/event-stream; encoding=utf-8",
                    )
                else:
                    print('ERROR: Unknown content-type: ' + response.headers.get('content-type'))
                    self.read_task = None
                    #self.semaphore.release()
            else:
                # in this case we got a non-200 response code, i.e., an error
                data = response.reason
                #self.read_task = None
                #self.semaphore.release()
                response.headers.discard('content-length')
                return JSONResponse(
                    status_code=response.status,
                    content={'message': response.reason},
                    headers=dict(response.headers)
                )
        
        except Exception as e:
            print('ERROR: In handle_request: ', e)
            raise
        finally:
            pass

    def response_generator(self, stream_queue, read_task):
        while True:
            try:
                data = stream_queue.get(timeout=0.1)  # Get with timeout to handle stop event
                if data == "data: [DONE]\n\n":
                    yield data
                    return
                else:
                    yield data
            except queue.Empty:
                pass

app = FastAPI()
omnibot = OmniBot()

@app.route("/{path:path}", methods=["GET", "POST"])
async def proxy_request(request: Request):
    try:
        return await omnibot.handle_request(request)
    except asyncio.CancelledError:
        print("Exit completions request early on cancellation")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
