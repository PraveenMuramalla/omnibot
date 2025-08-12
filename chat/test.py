import os
import time
import openai

client = openai.OpenAI(
    api_key=os.environ.get('CBORG_API_KEY'),
    base_url="http://localhost:8000"
)

def ask(prompt, model='lbl/cborg-chat', system_prompt=None, max_retry=10, temperature=0.0, timeout=600, debug=False):

    start = time.time()

    messages = []

    # prepend the system prompt if it was provided
    if system_prompt is not None:
        messages.append({
            "role": "system",
            "content": system
        })

    # add the user prompt
    messages.append(
        {
            "role": "user",
            "content": prompt
        }
    )

    n = 0

    if debug:
        print("ask_cborg(): Prompt:" + prompt)

    # loop until max_retry
    while True:

        n += 1

        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                stream=True,
                timeout=timeout
            )


            # assemble streaming bits
            content = []

            i = 1
            for chunk in response:
                if chunk.choices[0].delta.content is not None:
                    content.append(chunk.choices[0].delta.content)

                if debug:
                    if i == 1:
                        print('ask_cborg(): Reply: ' + chunk.choices[0].delta.content, end='')
                    elif i % 30 == 0:
                        # print chunk with a line break
                        print(chunk.choices[0].delta.content)
                    else:
                        print(chunk.choices[0].delta.content, end='')
                    i += 1

            if debug:
                print("ask_cborg(): Response took ", time.time()-start, 'seconds')

            return ''.join(content)

        except Exception as e:
            if n < max_retry:
                print(f"ask_cborg() ERROR(Attempt {n}/{max_retry}):", str(e))
                time.sleep(max(1,n*5)) # sleep wait will increase by 5 seconds with each failure
                n += 1
            else:
                # giving up and raising the Exception
                raise e



#ask("What is a QEW?", model="ehs-electricalsafety", debug=True)
#ask("What is CBorg?", model="it-scienceit", debug=True)
#ask("Where is the Science IT github repo?", model="lbl/llama", debug=True)
ask("Hi", model="lbl/llama", debug=True)


