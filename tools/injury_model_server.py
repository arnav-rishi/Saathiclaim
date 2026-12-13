"""Serve the injury model trained on Adaption (AutoScientist checkpoint) over HTTP.

Contract expected by app/services/injury_model.py:
  POST /classify {"text": "..."}  ->  {"injury": true|false, "score": 0..1}

The AutoScientist checkpoint is an instruction-tuned generative model, so we prompt it with the SAME
template used for training (tools/adaption_train.py) and read back "injury" / "no_injury".

  tar -xzf data/adaption/best-checkpoint.tgz -C data/adaption/model
  pip install fastapi uvicorn transformers torch accelerate
  MODEL_DIR=data/adaption/model uvicorn tools.injury_model_server:app --port 8090
  # .env: INJURY_MODEL_URL=http://127.0.0.1:8090/classify
(If MODEL_DIR has nested folders, point it at the one containing config.json.)
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from pydantic import BaseModel, Field

from tools.adaption_train import PROMPT_TEMPLATE

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
_model = None


class In(BaseModel):
    text: str = Field(max_length=500)


def load():
    global _model
    if _model is None:
        from transformers import AutoModelForCausalLM, AutoTokenizer  # heavy imports only when used

        path = os.environ["MODEL_DIR"]
        tok = AutoTokenizer.from_pretrained(path)
        model = AutoModelForCausalLM.from_pretrained(path, device_map="auto")
        _model = (tok, model)
    return _model


@app.post("/classify")
def classify(body: In) -> dict:
    tok, model = load()
    prompt = PROMPT_TEMPLATE.format(text=body.text)
    if getattr(tok, "chat_template", None):
        prompt = tok.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True)
    inputs = tok(prompt, return_tensors="pt").to(model.device)
    out = model.generate(**inputs, max_new_tokens=5, do_sample=False)
    answer = tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip().lower()
    injury = answer.startswith("injury")
    return {"injury": injury, "score": 1.0 if injury else 0.0, "raw": answer[:20]}
