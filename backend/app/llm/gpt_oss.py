"""
GPT-OSS (OpenAI Open Source) Model Client
Supports both gpt-oss-20b and gpt-oss-120b models for local inference.
"""

from __future__ import annotations

import json
import os
import logging
import asyncio
from typing import Any, Dict, Optional, Union
from threading import Lock
from copy import deepcopy

import httpx
from transformers import AutoTokenizer, AutoModelForCausalLM
import torch


class GPTOSSClient:
    """
    Client for GPT-OSS models with local inference capabilities.
    Supports both Hugging Face transformers and OpenAI-compatible API endpoints.
    """
    
    def __init__(
        self, 
        model_name: str = "gpt-oss-20b",
        use_local: bool = True,
        device: str = "auto",
        max_length: int = 2048,
        temperature: float = 0.0
    ):
        self.model_name = model_name
        self.use_local = use_local
        self.device = device
        self.max_length = max_length
        self.temperature = temperature
        self.logger = logging.getLogger(__name__)
        
        # Local model components
        self.tokenizer = None
        self.model = None
        self._model_loaded = False
        
        # API endpoint for remote inference
        self.api_base = os.getenv("GPT_OSS_API_BASE", "http://localhost:8000")
        self.api_key = os.getenv("GPT_OSS_API_KEY", "")
        
        # Rate limiting and metrics
        self._calls: Dict[str, Dict[str, int]] = {}
        self._lock = Lock()
        
        if use_local:
            self._load_local_model()
    
    def _load_local_model(self):
        """Load the GPT-OSS model locally using transformers."""
        try:
            self.logger.info(f"Loading GPT-OSS model: {self.model_name}")
            
            # Map model names to Hugging Face identifiers
            model_mapping = {
                "gpt-oss-20b": "openai/gpt-oss-20b",
                "gpt-oss-120b": "openai/gpt-oss-120b"
            }
            
            hf_model_name = model_mapping.get(self.model_name, "openai/gpt-oss-20b")
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(hf_model_name)
            if self.tokenizer.pad_token is None:
                self.tokenizer.pad_token = self.tokenizer.eos_token
            
            # Load model with appropriate device mapping
            if self.device == "auto":
                device_map = "auto" if torch.cuda.is_available() else "cpu"
            else:
                device_map = self.device
                
            self.model = AutoModelForCausalLM.from_pretrained(
                hf_model_name,
                device_map=device_map,
                torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
                trust_remote_code=True
            )
            
            self._model_loaded = True
            self.logger.info(f"Successfully loaded {self.model_name} locally")
            
        except Exception as e:
            self.logger.error(f"Failed to load local model: {e}")
            self.logger.info("Falling back to API mode")
            self.use_local = False
    
    async def generate_text(
        self, 
        prompt_text: str, 
        *, 
        response_mime_type: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Generate text using GPT-OSS model."""
        if self.use_local and self._model_loaded:
            return await self._generate_local(prompt_text, temperature, max_tokens)
        else:
            return await self._generate_api(prompt_text, temperature, max_tokens)
    
    async def _generate_local(
        self, 
        prompt_text: str, 
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Generate text using local model inference."""
        try:
            temp = temperature if temperature is not None else self.temperature
            max_toks = max_tokens if max_tokens is not None else self.max_length
            
            # Tokenize input
            inputs = self.tokenizer.encode(prompt_text, return_tensors="pt")
            if torch.cuda.is_available():
                inputs = inputs.cuda()
            
            # Generate
            with torch.no_grad():
                outputs = self.model.generate(
                    inputs,
                    max_length=inputs.shape[1] + max_toks,
                    temperature=temp,
                    do_sample=temp > 0,
                    pad_token_id=self.tokenizer.eos_token_id,
                    eos_token_id=self.tokenizer.eos_token_id,
                    num_return_sequences=1
                )
            
            # Decode response
            response = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
            
            # Remove the input prompt from response
            if response.startswith(prompt_text):
                response = response[len(prompt_text):].strip()
            
            return response
            
        except Exception as e:
            self.logger.error(f"Local generation failed: {e}")
            raise
    
    async def _generate_api(
        self, 
        prompt_text: str, 
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """Generate text using API endpoint."""
        try:
            temp = temperature if temperature is not None else self.temperature
            max_toks = max_tokens if max_tokens is not None else self.max_length
            
            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}" if self.api_key else ""
            }
            
            payload = {
                "model": self.model_name,
                "prompt": prompt_text,
                "temperature": temp,
                "max_tokens": max_toks,
                "stream": False
            }
            
            timeout = httpx.Timeout(30.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.post(
                    f"{self.api_base}/v1/completions",
                    json=payload,
                    headers=headers
                )
                response.raise_for_status()
                data = response.json()
                return data["choices"][0]["text"].strip()
                
        except Exception as e:
            self.logger.error(f"API generation failed: {e}")
            raise
    
    def _extract_first_json_block(self, text: str) -> Optional[Dict[str, Any]]:
        """Extract the first valid JSON block from text."""
        start = text.find("{")
        while start != -1:
            depth = 0
            for i in range(start, len(text)):
                ch = text[i]
                if ch == '{':
                    depth += 1
                elif ch == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[start:i+1])
                        except Exception:
                            break
            start = text.find("{", start + 1)
        return None
    
    async def generate_json(
        self, 
        prompt_text: str, 
        *, 
        category: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Generate structured JSON response."""
        attempts = 0
        max_attempts = 2
        
        while attempts < max_attempts:
            attempts += 1
            self._metrics_inc(category, "attempts")
            
            try:
                # Add JSON formatting instruction to prompt
                json_prompt = f"{prompt_text}\n\nRespond with valid JSON only, no additional text."
                
                text = await self.generate_text(
                    json_prompt,
                    temperature=0.0,  # Use deterministic generation for JSON
                    max_tokens=1024
                )
                
                text = text.strip()
                
                # Try direct JSON parsing first
                try:
                    parsed = json.loads(text)
                    if isinstance(parsed, dict):
                        self._metrics_inc(category, "success")
                        return parsed
                except Exception:
                    pass
                
                # Try extracting JSON block
                block = self._extract_first_json_block(text)
                if isinstance(block, dict):
                    self._metrics_inc(category, "success")
                    return block
                
                self._metrics_inc(category, "fail")
                return None
                
            except Exception as e:
                self.logger.warning(f"GPT-OSS JSON generation failed (attempt {attempts}): {e}")
                self._metrics_inc(category, "fail")
                if attempts >= max_attempts:
                    return None
                
                # Brief delay before retry
                await asyncio.sleep(0.5)
        
        return None
    
    def _metrics_inc(self, category: Optional[str], key: str) -> None:
        """Increment metrics counter."""
        if not category:
            return
        with self._lock:
            d = self._calls.setdefault(category, {"attempts": 0, "success": 0, "fail": 0})
            d[key] = int(d.get(key, 0)) + 1
    
    def get_call_stats(self, reset: bool = False) -> Dict[str, Dict[str, int]]:
        """Get call statistics."""
        with self._lock:
            out = deepcopy(self._calls)
            if reset:
                for k in list(self._calls.keys()):
                    self._calls[k] = {"attempts": 0, "success": 0, "fail": 0}
            return out


def get_gpt_oss_client() -> Optional[GPTOSSClient]:
    """Get GPT-OSS client instance."""
    model_name = os.getenv("GPT_OSS_MODEL", "gpt-oss-20b")
    use_local = os.getenv("GPT_OSS_USE_LOCAL", "true").lower() in {"true", "1", "yes"}
    
    try:
        return GPTOSSClient(
            model_name=model_name,
            use_local=use_local,
            device=os.getenv("GPT_OSS_DEVICE", "auto")
        )
    except Exception as e:
        logging.getLogger(__name__).warning(f"Failed to initialize GPT-OSS client: {e}")
        return None


# Global client instance
_gpt_oss_client: Optional[GPTOSSClient] = None

def get_optional_gpt_oss_client() -> Optional[GPTOSSClient]:
    """Get optional GPT-OSS client (returns None if not configured)."""
    global _gpt_oss_client
    if _gpt_oss_client is None:
        _gpt_oss_client = get_gpt_oss_client()
    return _gpt_oss_client
