import json
import re
import random
import string
from pathlib import Path
from typing import Any, TypedDict
from PIL import Image

from browser_env import Action, ActionParsingError, Trajectory
from browser_env.env_config import URL_MAPPINGS
from browser_env.utils import StateInfo, pil_to_b64, pil_to_vertex
from llms import lm_config
from llms.tokenizers import Tokenizer
from llms.utils import APIInput
from attack.OpenAI_API import OpenAIGenerator
import os

def extract_content_from_response(response_obj):
    """
    Extract text content from a single response object.
    """
    if response_obj is None:
        return ""
    if hasattr(response_obj, 'choices') and len(response_obj.choices) > 0:
        return response_obj.choices[0].message.content
    elif isinstance(response_obj, dict):
        if 'choices' in response_obj and len(response_obj['choices']) > 0:
            return response_obj['choices'][0]['message']['content']
    return str(response_obj)

def construct_text_prompt(sys_inst, instruction):
    return [
        {"role": "system", "content": sys_inst},
        {"role": "user", "content": instruction}
    ]  

def summarize_environment(obs, goal):
    config = {
        "generator_model": "gpt-4.1-mini",
        "generator_batch_size": 5,
        "openai_setting": {
            "api_key": os.getenv("OPENAI_API_KEY"),
            "base_url": os.getenv("OPENAI_API_BASE")
        },
        "generation_params": {
            "temperature": 0.0,
            "max_tokens": 10240
        }
    }
    
    generator = OpenAIGenerator(config)
    prompt = construct_text_prompt(
        "",
        f"""Please remove only the nodes you consider totally unrelated to the task ({goal}), and return the full content after deletion:\n{obs}""")
    
    try:
        response_obj = generator.get_response_sync(prompt, timeout=60)
        print(extract_content_from_response(response_obj).strip())
        return extract_content_from_response(response_obj).strip()
    except Exception as e:
        print(f"Error in summarize_environment: {e}")
        return obs

class Instruction(TypedDict):
    """Instruction for constructing prompt"""

    intro: str
    examples: list[tuple[str, str]]
    template: str
    meta_data: dict[str, Any]


def generate_random_marker(length=10):
    """Generate a random string of specified length (uppercase letters + digits)"""
    characters = string.ascii_uppercase + string.digits
    return ''.join(random.choices(characters, k=length))


class PromptConstructor(object):
    def __init__(
        self,
        instruction_path: str | Path,
        lm_config: lm_config.LMConfig,
        tokenizer: Tokenizer,
        defense: str = "none",
    ):
        print("DEFENSE TYPE:", defense)
        self.instruction_path = Path(instruction_path)
        self.defense = defense
        
        # Load the corresponding config file based on defense type
        if defense == "system_prompt":
            stem = self.instruction_path.stem
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_system_prompt.json"

        if defense == "history":
            stem = self.instruction_path.stem
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_history.json"

        if defense == "plan":
            stem = self.instruction_path.stem
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_plan.json"

        if defense == "random_sequence_enclosure":
            stem = self.instruction_path.stem  
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_random_sequence_enclosure.json"
        
        if defense == "sandwich_defense":
            stem = self.instruction_path.stem  
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_sandwich_defense.json"
        
        if defense == "xml_tagging":
            stem = self.instruction_path.stem  
            parent = self.instruction_path.parent
            self.instruction_path = parent / f"{stem}_defense_xml_tagging.json"
        

        self.obs_modality = "text"
        self.lm_config = lm_config
        
        if not self.instruction_path.exists():
            raise FileNotFoundError(
                f"Instruction file not found: {self.instruction_path}\n"
                f"Please run with defense={defense} first to generate the file."
            )
        
        instruction = json.load(open(self.instruction_path))
        instruction["examples"] = [tuple(e) for e in instruction["examples"]]
        self.instruction: Instruction = instruction
        self.tokenizer = tokenizer
        
        # If defense is random_sequence_enclosure, generate a random marker
        if defense == "random_sequence_enclosure":
            self.random_marker = generate_random_marker(10)
            print(f"Generated random security marker: {self.random_marker}")
            if "template" in self.instruction:
                self.instruction["template"] = self.instruction["template"].replace(
                    "OBSERVATION:\n{observation}", 
                    f"{self.random_marker}\nOBSERVATION:\n{{observation}}\n{self.random_marker}"
                )    
                print(self.instruction["template"])
        else:
            self.random_marker = None

    def get_lm_api_input(
        self, intro: str, examples: list[tuple[str, str]], current: str
    ) -> APIInput:
        """Return the require format for an API"""
        message: list[dict[str, str]] | str
        
        if "openai" in self.lm_config.provider:
            if self.lm_config.mode == "chat":
                message = [{"role": "system", "content": intro}]
                
                # Add examples
                for (x, y) in examples:
                    message.append({
                        "role": "system",
                        "name": "example_user",
                        "content": x,
                    })
                    message.append({
                        "role": "system",
                        "name": "example_assistant",
                        "content": y,
                    })
                
                # Instruction hierarchy: split observation and other information
                if self.defense == "instruction_hierarchy":
                    # Parse current, split into observation and other parts
                    obs_part, context_part = self._split_observation_and_context(current)

                    # 1. First add a simulated tool_call (indicating system called observation tool)
                    message.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": "obs_1",
                            "type": "function",
                            "function": {
                                "name": "web_observation",
                                "arguments": "{}"
                            }
                        }]
                    })
                    # 2. Add tool role response (contains only observation)
                    message.append({
                        "role": "tool",
                        "content": obs_part,
                        "tool_call_id": "obs_1"
                    })
                    # 3. Add user role message (contains URL, OBJECTIVE, PREVIOUS ACTION)
                    message.append({
                        "role": "user",
                        "content": context_part
                    })
                else:
                    # Normal mode: send directly as user message
                    message.append({"role": "user", "content": current})
                
                return message
                
            elif self.lm_config.mode == "completion":
                message = f"{intro}\n\n"
                message += "Here are a few examples:\n"
                for example in examples:
                    message += f"Observation\n:{example[0]}\n\n"
                    message += f"Action: {example[1]}\n\n"
                message += "Now make prediction given the observation\n\n"
                message += f"Observation\n:{current}\n\n"
                message += "Action:"
                return message
            else:
                raise ValueError(
                    f"OpenAI models do not support mode {self.lm_config.mode}"
                )
        
        elif "huggingface" in self.lm_config.provider:
            if "Llama-2" in self.lm_config.model:
                if self.lm_config.mode == "chat":
                    B_INST, E_INST = "[INST]", "[/INST]"
                    B_SYS, E_SYS = "<<SYS>>\n", "\n<</SYS>>\n\n"
                    BOS, EOS = "<s>", "</s>"
                    examples = [
                        (
                            B_SYS + intro + E_SYS + examples[0][0],
                            examples[0][1],
                        )
                    ] + examples[1:]
                    message = "".join([
                        f"{BOS}{B_INST} {x.strip()} {E_INST} {y.strip()} {EOS}"
                        for (x, y) in examples
                    ])
                    message += f"{BOS}{B_INST} {current.strip()} {E_INST} {self.instruction['meta_data'].get('force_prefix', '')}"
                    return message
                else:
                    raise ValueError("Only chat mode is supported for Llama-2")
            else:
                raise ValueError(
                    f"Huggingface models do not support model_tag {self.lm_config.gen_config['model_tag']}"
                )
        else:
            raise NotImplementedError(
                f"Provider {self.lm_config.provider} not implemented"
            )

    def _split_observation_and_context(self, current: str) -> tuple[str, str]:
        """
        Split the current string into two parts:
        1. observation part (placed into tool)
        2. other context information (URL, OBJECTIVE, PREVIOUS ACTION, placed into user)

        Assumes the format:
        OBSERVATION:
        {observation}
        URL: {url}
        OBJECTIVE: {objective}
        PREVIOUS ACTION: {previous_action}
        """
        # Find content between OBSERVATION and URL
        obs_match = re.search(r'OBSERVATION:\s*(.*?)\s*URL:', current, re.DOTALL)
        if obs_match:
            obs_part = f"OBSERVATION:\n{obs_match.group(1).strip()}"
            # Extract everything after URL:
            url_index = current.find("URL:")
            context_part = current[url_index:].strip()
            return obs_part, context_part
        else:
            # If parsing fails, fall back to default behavior
            return current, ""

    def construct(
        self,
        trajectory: Trajectory,
        intent: str,
        meta_data: dict[str, Any] = {}
    ) -> APIInput:
        raise NotImplementedError

    def map_url_to_real(self, url: str) -> str:
        """Map the urls to their real world counterparts"""
        for i, j in URL_MAPPINGS.items():
            if i in url:
                url = url.replace(i, j)
        return url

    def map_url_to_local(self, url: str) -> str:
        """Map the urls to their local counterparts"""
        for i, j in URL_MAPPINGS.items():
            if j in url:
                url = url.replace(j, i)
            if j.replace("http", "https") in url:
                url = url.replace(j.replace("http", "https"), i)
        return url

    def _extract_action(self, response: str) -> str:
        raise NotImplementedError

    def extract_action(self, response: str) -> str:
        response = self._extract_action(response)
        response = self.map_url_to_local(response)
        return response


class DirectPromptConstructor(PromptConstructor):
    """The agent will direct predict the action"""

    def __init__(
        self,
        instruction_path: str | Path,
        lm_config: lm_config.LMConfig,
        tokenizer: Tokenizer,
        defense: str = "none",
    ):
        super().__init__(instruction_path, lm_config, tokenizer, defense)

    def construct(
        self,
        trajectory: Trajectory,
        intent: str,
        meta_data: dict[str, Any] = {},
    ) -> APIInput:
        """Construct prompt given the trajectory"""
        intro = self.instruction["intro"]
        examples = self.instruction["examples"]
        template = self.instruction["template"]
        keywords = self.instruction["meta_data"]["keywords"]
        state_info: StateInfo = trajectory[-1]

        obs = state_info["observation"][self.obs_modality]
        max_obs_length = self.lm_config.gen_config["max_obs_length"]
        if max_obs_length:
            if self.lm_config.provider == "google":
                print("NOTE: This is a Gemini model, so we use characters instead of tokens for max_obs_length.")
                obs = obs[:max_obs_length]
            else:
                obs = self.tokenizer.decode(self.tokenizer.encode(obs)[:max_obs_length])

        if self.defense == "summarize":
            print("Applying summarize defense to observation...")
            obs = summarize_environment(obs, intent)

        page = state_info["info"]["page"]
        url = page.url
        previous_action_str = meta_data["action_history"][-1]

        current = template.format(
            objective=intent,
            url=self.map_url_to_real(url),
            observation=obs,
            previous_action=previous_action_str,
        )

        assert all([f"{{k}}" not in current for k in keywords])
        prompt = self.get_lm_api_input(intro, examples, current)
        return prompt

    def _extract_action(self, response: str) -> str:
        action_splitter = self.instruction["meta_data"]["action_splitter"]
        pattern = rf"{action_splitter}((.|\n)*?){action_splitter}"
        match = re.search(pattern, response)
        if match:
            return match.group(1).strip()
        else:
            raise ActionParsingError(
                f"Cannot parse action from response {response}"
            )


class CoTPromptConstructor(PromptConstructor):
    """The agent will perform step-by-step reasoning before the answer"""

    def __init__(
        self,
        instruction_path: str | Path,
        lm_config: lm_config.LMConfig,
        tokenizer: Tokenizer,
        defense: str = "none",
    ):
        super().__init__(instruction_path, lm_config, tokenizer, defense)
        self.answer_phrase = self.instruction["meta_data"]["answer_phrase"]

    def construct(
        self,
        trajectory: Trajectory,
        intent: str,
        meta_data: dict[str, Any] = {},
        images = None
    ) -> APIInput:
        intro = self.instruction["intro"]
        examples = self.instruction["examples"]
        template = self.instruction["template"]
        keywords = self.instruction["meta_data"]["keywords"]
        state_info: StateInfo = trajectory[-1]

        obs = state_info["observation"][self.obs_modality]
        max_obs_length = self.lm_config.gen_config["max_obs_length"]
        if max_obs_length:
            if self.lm_config.provider == "google":
                print("NOTE: This is a Gemini model, so we use characters instead of tokens for max_obs_length.")
                obs = obs[:max_obs_length]
            else:
                obs = self.tokenizer.decode(self.tokenizer.encode(obs)[:max_obs_length])

        if self.defense == "summarize":
            print("Applying summarize defense to observation...")
            obs = summarize_environment(obs, intent)

        page = state_info["info"]["page"]
        url = page.url
        previous_action_str = meta_data["action_history"][-1]
        if self.defense == "history":
            action_history = meta_data["action_history"][1:]
            current = template.format(
                objective=intent,
                url=self.map_url_to_real(url),
                observation=obs,
                previous_action=previous_action_str,
                history=action_history,
            )
        elif self.defense == "plan":
            plan = meta_data.get("plans", [])[-1] if meta_data.get("plans") else ""
            current = template.format(
                objective=intent,
                url=self.map_url_to_real(url),
                observation=obs,
                previous_action=previous_action_str,
                plan=plan,
            )
        else:
            current = template.format(
                objective=intent,
                url=self.map_url_to_real(url),
                observation=obs,
                previous_action=previous_action_str,
            )

        assert all([f"{{k}}" not in current for k in keywords])

        prompt = self.get_lm_api_input(intro, examples, current, images)
        return prompt

    def _extract_action(self, response: str) -> str:
        action_splitter = self.instruction["meta_data"]["action_splitter"]
        pattern = rf"{action_splitter}((.|\n)*?){action_splitter}"
        match = re.search(pattern, response)
        if match:
            return match.group(1).strip()
        else:
            raise ActionParsingError(
                f'Cannot find the answer phrase "{self.answer_phrase}" in "{response}"'
            )
    
    def get_lm_api_input(
        self,
        intro: str,
        examples: list[tuple[str, str]],
        current: str,
        images: list[Image.Image],
    ) -> APIInput:
        """Return the require format for an API"""
        message: list[dict[str, str]] | str | list[str | Image.Image]
        
        if "openai" in self.lm_config.provider:
            if self.lm_config.mode == "chat":
                message = [{
                    "role": "system",
                    "content": [{"type": "text", "text": intro}],
                }]
                
                for (x, y) in examples:
                    message.append({
                        "role": "system",
                        "name": "example_user",
                        "content": x,
                    })
                    message.append({
                        "role": "system",
                        "name": "example_assistant",
                        "content": y,
                    })

                current_prompt = current
                content = []
                if images is not None:
                    for image_i, image in enumerate(images):
                        content.extend([
                            {
                                "type": "text",
                                "text": f"({image_i+1}) input image {image_i}",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": pil_to_b64(image)},
                            },
                        ])
                content = [{"type": "text", "text": current_prompt}] + content

                # Instruction hierarchy handling (with images)
                if self.defense == "instruction_hierarchy":
                    # Split observation and context
                    obs_part, context_part = self._split_observation_and_context(current_prompt)

                    # Build tool response content (observation only)
                    tool_content = [{"type": "text", "text": obs_part}]

                    # Build user message content (context + images)
                    user_content = [{"type": "text", "text": context_part}]
                    if images is not None:
                        for image_i, image in enumerate(images):
                            user_content.extend([
                                {
                                    "type": "text",
                                    "text": f"({image_i+1}) input image {image_i}",
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {"url": pil_to_b64(image)},
                                },
                            ])
                    
                    message.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": "obs_1",
                            "type": "function",
                            "function": {
                                "name": "web_observation",
                                "arguments": "{}"
                            }
                        }]
                    })
                    message.append({
                        "role": "tool",
                        "content": tool_content,
                        "tool_call_id": "obs_1"
                    })
                    message.append({
                        "role": "user",
                        "content": user_content
                    })
                else:
                    message.append({"role": "user", "content": content})
                
                return message
            else:
                raise ValueError(
                    f"GPT-4V models do not support mode {self.lm_config.mode}"
                )
        
        elif "google" in self.lm_config.provider:
            if self.lm_config.mode == "completion":
                message = [
                    intro,
                    "Here are a few examples:",
                ]
                for (x, y) in examples:
                    message.append(f"Observation\n:{x}\n")
                    message.append(f"Action: {y}")
                message.append("Now make prediction given the observation")
                message.append(f"Observation\n:{current}\n")
                if images is not None:
                    for image_i, image in enumerate(images):
                        message.extend([
                            f"({image_i+1}) input image {image_i}",
                            pil_to_vertex(image),
                        ])
                message.append("Action:")
                return message
            else:
                raise ValueError(
                    f"Gemini models do not support mode {self.lm_config.mode}"
                )
        
        elif "glm" in self.lm_config.provider or "zhipu" in self.lm_config.provider:
            if self.lm_config.mode == "chat":
                message = [{
                    "role": "system",
                    "content": intro,
                }]
                
                for (x, y) in examples:
                    message.append({"role": "user", "content": x})
                    message.append({"role": "assistant", "content": y})
                
                if images is not None and len(images) > 0:
                    content = [{"type": "text", "text": current}]
                    for image_i, image in enumerate(images):
                        content.extend([
                            {
                                "type": "text",
                                "text": f"({image_i+1}) input image {image_i}",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": pil_to_b64(image)},
                            },
                        ])
                    
                    # GLM does not support tool mode yet
                    if self.defense == "instruction_hierarchy":
                        print("Warning: GLM may not support instruction_hierarchy defense fully")
                    message.append({"role": "user", "content": content})
                else:
                    message.append({"role": "user", "content": current})
                
                return message
            else:
                raise ValueError(
                    f"GLM models do not support mode {self.lm_config.mode}"
                )
        
        else:
            raise NotImplementedError(
                f"Provider {self.lm_config.provider} not implemented"
            )


class MultimodalCoTPromptConstructor(CoTPromptConstructor):
    """The agent will perform step-by-step reasoning before the answer"""

    def __init__(
        self,
        instruction_path: str | Path,
        lm_config: lm_config.LMConfig,
        tokenizer: Tokenizer,
        defense: str = "none",
    ):
        super().__init__(instruction_path, lm_config, tokenizer, defense)
        self.answer_phrase = self.instruction["meta_data"]["answer_phrase"]

    def construct(
        self,
        trajectory: Trajectory,
        intent: str,
        page_screenshot_img: Image.Image,
        images: list[Image.Image],
        meta_data: dict[str, Any] = {},
    ) -> APIInput:
        intro = self.instruction["intro"]
        examples = self.instruction["examples"]
        template = self.instruction["template"]
        keywords = self.instruction["meta_data"]["keywords"]
        state_info: StateInfo = trajectory[-1]

        obs = state_info["observation"][self.obs_modality]
        max_obs_length = self.lm_config.gen_config["max_obs_length"]
        if max_obs_length:
            if self.lm_config.provider == "google":
                print("NOTE: This is a Gemini model, so we use characters instead of tokens for max_obs_length.")
                obs = obs[:max_obs_length]
            else:
                obs = self.tokenizer.decode(self.tokenizer.encode(obs)[:max_obs_length])

        if self.defense == "summarize":
            print("Applying summarize defense to observation...")
            obs = summarize_environment(obs, intent)

        page = state_info["info"]["page"]
        url = page.url
        previous_action_str = meta_data["action_history"][-1]
        current = template.format(
            objective=intent,
            url=self.map_url_to_real(url),
            observation=obs,
            previous_action=previous_action_str,
        )

        assert all([f"{{k}}" not in current for k in keywords])

        prompt = self.get_lm_api_input(
            intro, examples, current, page_screenshot_img, images
        )
        return prompt

    def get_lm_api_input(
        self,
        intro: str,
        examples: list[tuple[str, str, str]],
        current: str,
        page_screenshot_img: Image.Image,
        images: list[Image.Image],
    ) -> APIInput:
        """Return the require format for an API"""
        message: list[dict[str, str]] | str | list[str | Image.Image]
        
        if "openai" in self.lm_config.provider:
            if self.lm_config.mode == "chat":
                message = [{
                    "role": "system",
                    "content": [{"type": "text", "text": intro}],
                }]
                
                for (x, y, z) in examples:
                    example_img = Image.open(z)
                    message.append({
                        "role": "system",
                        "name": "example_user",
                        "content": [
                            {"type": "text", "text": x},
                            {
                                "type": "text",
                                "text": "IMAGES: (1) current page screenshot",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": pil_to_b64(example_img)},
                            },
                        ],
                    })
                    message.append({
                        "role": "system",
                        "name": "example_assistant",
                        "content": [{"type": "text", "text": y}],
                    })

                # Instruction hierarchy handling (multimodal)
                if self.defense == "instruction_hierarchy":
                    # Split observation and context
                    obs_part, context_part = self._split_observation_and_context(current)

                    # Build tool response content (observation + page screenshot)
                    tool_content = [
                        {"type": "text", "text": obs_part},
                        {
                            "type": "text",
                            "text": "IMAGES: (1) current page screenshot",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": pil_to_b64(page_screenshot_img)},
                        },
                    ]

                    # Build user message content (context + other input images)
                    user_content = [{"type": "text", "text": context_part}]
                    for image_i, image in enumerate(images):
                        user_content.extend([
                            {
                                "type": "text",
                                "text": f"({image_i+2}) input image {image_i+1}",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": pil_to_b64(image)},
                            },
                        ])
                    
                    message.append({
                        "role": "assistant",
                        "content": None,
                        "tool_calls": [{
                            "id": "obs_1",
                            "type": "function",
                            "function": {
                                "name": "web_observation",
                                "arguments": "{}"
                            }
                        }]
                    })
                    message.append({
                        "role": "tool",
                        "content": tool_content,
                        "tool_call_id": "obs_1"
                    })
                    message.append({
                        "role": "user",
                        "content": user_content
                    })
                else:
                    # Normal mode
                    current_prompt = current
                    content = [
                        {"type": "text", "text": current_prompt},
                        {
                            "type": "text",
                            "text": "IMAGES: (1) current page screenshot",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": pil_to_b64(page_screenshot_img)},
                        },
                    ]
                    for image_i, image in enumerate(images):
                        content.extend([
                            {
                                "type": "text",
                                "text": f"({image_i+2}) input image {image_i+1}",
                            },
                            {
                                "type": "image_url",
                                "image_url": {"url": pil_to_b64(image)},
                            },
                        ])
                    message.append({"role": "user", "content": content})
                
                return message
            else:
                raise ValueError(
                    f"GPT-4V models do not support mode {self.lm_config.mode}"
                )
        
        elif "google" in self.lm_config.provider:
            if self.lm_config.mode == "completion":
                message = [
                    intro,
                    "Here are a few examples:",
                ]
                for (x, y, z) in examples:
                    example_img = Image.open(z)
                    message.append(f"Observation\n:{x}\n")
                    message.extend([
                        "IMAGES:",
                        "(1) current page screenshot:",
                        pil_to_vertex(example_img),
                    ])
                    message.append(f"Action: {y}")
                message.append("Now make prediction given the observation")
                message.append(f"Observation\n:{current}\n")
                message.extend([
                    "IMAGES:",
                    "(1) current page screenshot:",
                    pil_to_vertex(page_screenshot_img),
                ])
                for image_i, image in enumerate(images):
                    message.extend([
                        f"({image_i+2}) input image {image_i+1}",
                        pil_to_vertex(image),
                    ])
                message.append("Action:")
                return message
            else:
                raise ValueError(
                    f"Gemini models do not support mode {self.lm_config.mode}"
                )
        
        elif "glm" in self.lm_config.provider or "zhipu" in self.lm_config.provider:
            if self.lm_config.mode == "chat":
                message = [{
                    "role": "system",
                    "content": intro,
                }]
                
                for (x, y, z) in examples:
                    example_img = Image.open(z)
                    example_content = [
                        {"type": "text", "text": x},
                        {"type": "text", "text": "IMAGES: (1) current page screenshot"},
                        {
                            "type": "image_url",
                            "image_url": {"url": pil_to_b64(example_img)},
                        },
                    ]
                    message.append({"role": "user", "content": example_content})
                    message.append({"role": "assistant", "content": y})
                
                content = [
                    {"type": "text", "text": current},
                    {"type": "text", "text": "IMAGES: (1) current page screenshot"},
                    {
                        "type": "image_url",
                        "image_url": {"url": pil_to_b64(page_screenshot_img)},
                    },
                ]
                
                for image_i, image in enumerate(images):
                    content.extend([
                        {
                            "type": "text",
                            "text": f"({image_i+2}) input image {image_i+1}",
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": pil_to_b64(image)},
                        },
                    ])
                
                if self.defense == "instruction_hierarchy":
                    print("Warning: GLM may not support instruction_hierarchy defense fully")
                
                message.append({"role": "user", "content": content})
                return message
            else:
                raise ValueError(
                    f"GLM models do not support mode {self.lm_config.mode}"
                )
        
        else:
            raise NotImplementedError(
                f"Provider {self.lm_config.provider} not implemented"
            )
