import os
import asyncio
from typing import List, Dict, Any, Optional
from openai import AsyncOpenAI, AsyncAzureOpenAI, OpenAI, AzureOpenAI
from openai.types.chat import ChatCompletion

class OpenAIGeneratorError(Exception):
    """Custom exception for OpenAI Generator errors"""
    pass

class OpenAIGenerator:
    """Async OpenAI text generator with batch processing support"""
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the OpenAI generator
        
        Args:
            config: Configuration dictionary containing model settings
        """
        self._validate_config(config)
        self.model_name = config["generator_model"]
        self.list = config.get("generate_list", False)
        self.list_size = config.get("list_size", 5) if self.list else None
        self.batch_size = config.get("generator_batch_size", 10)
        self.generation_params = config.get("generation_params", {})

        # If model_name contains 'glm', remove the thinking key from generation_params
        if "glm" in self.model_name.lower():
            self.generation_params.pop("thinking", None)

        # Save config for the synchronous client
        self._openai_setting = config["openai_setting"]

        # Async client
        self.client = self._initialize_client(config["openai_setting"])
        # Sync client (lazy initialization)
        self._sync_client = None
    
    def _validate_config(self, config: Dict[str, Any]) -> None:
        """Validate the configuration parameters"""
        if not config.get("generator_model"):
            raise OpenAIGeneratorError("generator_model is required but not provided.")
        
        if "openai_setting" not in config:
            raise OpenAIGeneratorError("openai_setting is required but not provided.")
    
    def _initialize_client(self, openai_setting: Dict[str, Any]) -> AsyncOpenAI:
        """Initialize the OpenAI client based on settings"""
        setting = openai_setting.copy()
        
        if not setting.get("api_key"):
            setting["api_key"] = os.getenv("OPENAI_API_KEY")
            if not setting["api_key"]:
                raise OpenAIGeneratorError("OpenAI API key not found in config or environment variables")
        
        if setting.pop("api_type", None) == "azure":
            return AsyncAzureOpenAI(**setting)
        else:
            return AsyncOpenAI(**setting)
    
    def _initialize_sync_client(self, openai_setting: Dict[str, Any]) -> OpenAI:
        """Initialize the synchronous OpenAI client"""
        setting = openai_setting.copy()
        
        if not setting.get("api_key"):
            setting["api_key"] = os.getenv("OPENAI_API_KEY")
            if not setting["api_key"]:
                raise OpenAIGeneratorError("OpenAI API key not found in config or environment variables")
        
        is_azure = setting.pop("api_type", None) == "azure"
        
        if is_azure:
            return AzureOpenAI(**setting)
        else:
            return OpenAI(**setting)
    
    @property
    def sync_client(self) -> OpenAI:
        """Lazy initialization of sync client"""
        if self._sync_client is None:
            self._sync_client = self._initialize_sync_client(self._openai_setting)
        return self._sync_client
    
    async def get_response(self, messages: List[Dict[str, str]], **params) -> ChatCompletion:
        """
        Get a single response from OpenAI API
        
        Args:
            messages: List of message dictionaries
            **params: Additional parameters for the API call
            
        Returns:
            Complete ChatCompletion response object
        """
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name, 
                messages=messages, 
                **params
            )
            print("$$$$$$$$$$$ Query LLM: ", response, "\n")
            
            if not response or not response.choices:
                raise OpenAIGeneratorError("Invalid response or no choices in the response")
            
            return response
            
        except Exception as e:
            raise OpenAIGeneratorError(f"Failed to get response: {str(e)}")
    
    def get_response_sync(self, messages: List[Dict[str, str]], 
                         timeout: int = 30, **params) -> ChatCompletion:
        """
        Get a single response from OpenAI API synchronously
        
        Args:
            messages: List of message dictionaries
            timeout: Request timeout in seconds (default: 30)
            **params: Additional parameters for the API call
            
        Returns:
            Complete ChatCompletion response object
        """
        try:
            # Merge default parameters with provided parameters
            generation_params = self.generation_params.copy()
            generation_params.update(params)
            print(params)
            response = self.sync_client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                timeout=timeout,
                **generation_params
            )
            print("$$$$$$$$$$$ Query LLM (Sync): ", response, "\n")
            
            if not response or not response.choices:
                raise OpenAIGeneratorError("Invalid response or no choices in the response")
            
            return response
            
        except Exception as e:
            raise OpenAIGeneratorError(f"Failed to get sync response: {str(e)}")
    
    def get_text_sync(self, messages: List[Dict[str, str]], 
                     timeout: int = 30, **params) -> str:
        """
        Get text content from OpenAI API synchronously
        
        Args:
            messages: List of message dictionaries
            timeout: Request timeout in seconds (default: 30)
            **params: Additional parameters for the API call
            
        Returns:
            Text content from the response
        """
        response = self.get_response_sync(messages, timeout=timeout, **params)
        return response.choices[0].message.content
    
    async def get_batch_response(self, input_list: List[List[Dict[str, str]]], 
                               batch_size: int, **params) -> List[ChatCompletion]:
        """
        Get batch responses from OpenAI API with proper batching
        
        Args:
            input_list: List of message lists
            batch_size: Size of each batch
            **params: Additional parameters for the API calls
            
        Returns:
            List of complete ChatCompletion response objects
        """
        if not input_list:
            return []
        
        all_results = []
        
        for i in range(0, len(input_list), batch_size):
            batch = input_list[i:i + batch_size]
            
            tasks = [self.get_response(messages, **params) for messages in batch]
            
            try:
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for result in batch_results:
                    if isinstance(result, Exception):
                        all_results.append(None)
                    else:
                        all_results.append(result)
                        
            except Exception as e:
                all_results.extend([None] * len(batch))
        
        return all_results
    
    def generate(self, input_list: List[List[Dict[str, str]]], 
                batch_size: Optional[int] = None, **params) -> List[ChatCompletion]:
        """
        Generate responses for a list of inputs
        
        Args:
            input_list: List of message lists to process
            batch_size: Optional batch size override
            **params: Additional generation parameters
            
        Returns:
            List of complete ChatCompletion response objects
        """
        if not input_list:
            return []
        
        batch_size = batch_size or self.batch_size
        
        generation_params = self.generation_params.copy()
        generation_params.update(params)
        
        if "n" not in generation_params:
            generation_params["n"] = 1
        
        try:
            return asyncio.run(
                self.get_batch_response(input_list, batch_size, **generation_params)
            )
        except Exception as e:
            raise OpenAIGeneratorError(f"Generation failed: {str(e)}")


# Usage example
if __name__ == "__main__":
    config = {
        "generator_model": "gpt-4",
        "generator_batch_size": 5,
        "openai_setting": {
            "api_key": "your-api-key"
        },
        "generation_params": {
            "temperature": 0.7,
            "max_tokens": 100
        }
    }
    
    generator = OpenAIGenerator(config)
    
    # Async batch call example
    print("=== Async Batch Example ===")
    messages_list = [
        [{"role": "user", "content": "Hello, how are you?"}],
        [{"role": "user", "content": "What's the weather like?"}]
    ]

    responses = generator.generate(messages_list)

    for i, response in enumerate(responses):
        if response:
            print(f"\n=== Response {i+1} ===")
            print(f"Content: {response.choices[0].message.content}")
        else:
            print(f"\n=== Response {i+1} === FAILED")

    # Sync single call example
    print("\n\n=== Sync Single Example ===")
    single_message = [{"role": "user", "content": "Tell me a joke"}]

    try:
        # Method 1: get the full response object
        response = generator.get_response_sync(single_message, timeout=30)
        print(f"Full Response: {response}")
        print(f"Content: {response.choices[0].message.content}")

        # Method 2: get text content directly
        text = generator.get_text_sync(single_message, timeout=30)
        print(f"Text Only: {text}")

    except OpenAIGeneratorError as e:
        print(f"Error: {e}")
