import asyncio
from openai import AsyncOpenAI
from config import settings

async def test_model(model_name):
    client = AsyncOpenAI(
        api_key=settings.nim_api_key,
        base_url=settings.nim_base_url
    )

    system = "You are MOTHER, the ship computer of USCSS Nostromo. Respond in 1-3 terse sentences."
    question = "What is our current status?"

    try:
        resp = await client.chat.completions.create(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system},
                {'role': 'user', 'content': question}
            ],
            max_tokens=150,
            temperature=0.3
        )
        content = resp.choices[0].message.content
        print(f'{model_name}: {repr(content)}')
    except Exception as e:
        print(f'{model_name}: ERROR - {type(e).__name__}: {str(e)[:100]}')

models = [
    'google/gemma-3-4b-it',
    'google/gemma-3-12b-it',
    'mistralai/mistral-large-4-1t-a52b',
    'nvidia/nemotron-3-ultra-550b-a55b',
    'z-ai/glm-5.3-flash',
    'minimaxai/minimax-m3.1-flash',  # current
]

async def run():
    for m in models:
        await test_model(m)
        await asyncio.sleep(1)  # avoid rate limit

asyncio.run(run())