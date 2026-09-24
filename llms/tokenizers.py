from typing import Any
import os
import json

# TIKTOKEN_CACHE_DIR must be set in bashrc
if not os.environ.get('TIKTOKEN_CACHE_DIR'):
    raise EnvironmentError("TIKTOKEN_CACHE_DIR is not set")

import tiktoken
import tiktoken.model
from transformers import LlamaTokenizer  # type: ignore


MODEL_MAPPING_FILE = os.path.join(os.environ['TIKTOKEN_CACHE_DIR'], 'model_mapping.json')

# Default new model mapping
DEFAULT_NEW_MODELS = {
    "gpt-4.1-mini": "o200k_base",
    "gpt-4.1": "o200k_base",
    "o1": "o200k_base",
    "o1-mini": "o200k_base",
    "o1-preview": "o200k_base",
    "o3-mini": "o200k_base",
}


def load_model_mapping():
    """Load model mapping from a local file; use defaults if it does not exist."""
    if os.path.exists(MODEL_MAPPING_FILE):
        try:
            with open(MODEL_MAPPING_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load model mapping from {MODEL_MAPPING_FILE}: {e}")
    
    # Save default mapping to file
    try:
        os.makedirs(os.path.dirname(MODEL_MAPPING_FILE), exist_ok=True)
        with open(MODEL_MAPPING_FILE, 'w') as f:
            json.dump(DEFAULT_NEW_MODELS, f, indent=2)
        print(f"[INFO] Created default model mapping at {MODEL_MAPPING_FILE}")
    except Exception as e:
        print(f"[WARNING] Failed to save model mapping: {e}")
    
    return DEFAULT_NEW_MODELS


# Load and apply model mapping
_NEW_MODELS = load_model_mapping()
print(f"[DEBUG] Loaded model mappings: {_NEW_MODELS}")

# Patch tiktoken model mapping function
_original_encoding_name_for_model = tiktoken.model.encoding_name_for_model

def _patched_encoding_name_for_model(model_name: str) -> str:
    """Encoding mapping supporting new models."""
    if model_name in _NEW_MODELS:
        print(f"[DEBUG] Using custom mapping: {model_name} -> {_NEW_MODELS[model_name]}")
        return _NEW_MODELS[model_name]
    return _original_encoding_name_for_model(model_name)

tiktoken.model.encoding_name_for_model = _patched_encoding_name_for_model
print("[DEBUG] Patched tiktoken model mapping")


class Tokenizer(object):
    def __init__(self, provider: str, model_name: str) -> None:
        print(f"[DEBUG] Initializing Tokenizer with provider={provider}, model_name={model_name}")
        print(f"[DEBUG] Current TIKTOKEN_CACHE_DIR: {os.environ.get('TIKTOKEN_CACHE_DIR')}")
        
        if provider == "openai":
            try:
                print(f"[DEBUG] Attempting to load tiktoken encoding for model: {model_name}")
                self.tokenizer = tiktoken.encoding_for_model(model_name)
                print(f"[DEBUG] Successfully loaded encoding: {self.tokenizer.name}")
            except KeyError as e:
                print(f"[DEBUG] KeyError for model {model_name}: {e}")
                print(f"[DEBUG] Falling back to o200k_base encoding")
                self.tokenizer = tiktoken.get_encoding("o200k_base")
                print(f"[DEBUG] Successfully loaded fallback encoding")
            except Exception as e:
                print(f"[DEBUG] Unexpected error: {type(e).__name__}: {e}")
                raise
                
        elif provider == "huggingface":
            print(f"[DEBUG] Loading HuggingFace tokenizer: {model_name}")
            self.tokenizer = LlamaTokenizer.from_pretrained(model_name)
            self.tokenizer.add_special_tokens = False  # type: ignore[attr-defined]
            self.tokenizer.add_bos_token = False  # type: ignore[attr-defined]
            self.tokenizer.add_eos_token = False  # type: ignore[attr-defined]
            
        elif provider == "google":
            print(f"[DEBUG] Google provider - tokenizer set to None")
            self.tokenizer = None
            
        elif provider == "glm":
            print(f"[DEBUG] GLM provider - using cl100k_base encoding")
            try:
                self.tokenizer = tiktoken.get_encoding("cl100k_base")
                print(f"[DEBUG] Successfully loaded cl100k_base encoding")
            except Exception as e:
                print(f"[DEBUG] Failed to load tiktoken for GLM: {e}")
                self.tokenizer = None
                print(f"[DEBUG] Tokenizer set to None, will use character approximation")
        else:
            raise NotImplementedError(f"Provider {provider} is not implemented")
        
        print(f"[DEBUG] Tokenizer initialization complete")

    def encode(self, text: str) -> list[int]:
        return self.tokenizer.encode(text)

    def decode(self, ids: list[int]) -> str:
        return self.tokenizer.decode(ids)

    def __call__(self, text: str) -> list[int]:
        return self.tokenizer.encode(text)
