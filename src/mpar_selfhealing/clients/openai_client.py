import json
from openai import OpenAI
import time


class OpenAIClient:
    def __init__(self, model: str = "gpt-4o-mini"):
        self.client = OpenAI()
        self.model = model

    def generate_text(self, content: str, prompt: str) -> dict:

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": content},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
        )

        return {
            "text": response.choices[0].message.content.strip(),
        }

    def generate_structured(self, system: str, user: str, schema: dict) -> dict:

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user}
            ],
            response_format={
                "type": "json_schema",
                "json_schema": schema
            },
            temperature=0
        )

        raw = response.choices[0].message.content

        
        parsed = json.loads(raw)

        return {
            "data": parsed
        }