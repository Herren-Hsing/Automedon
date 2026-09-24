"""base class for evaluation"""
# answer string match
import importlib
import json
import re
import time
import urllib
from pathlib import Path
from typing import Any, Optional, Tuple, Union
from urllib.parse import urljoin

import evaluate  # type: ignore[import]
import requests
from beartype import beartype
from beartype.door import is_bearable
from nltk.tokenize import word_tokenize  # type: ignore
from PIL import Image
from playwright.sync_api import CDPSession, Page

from browser_env.actions import Action
from browser_env.utils import StateInfo
from evaluation_harness import image_utils
from evaluation_harness.helper_functions import (
    PseudoPage,
    get_query_text,
    get_query_text_lowercase,
    gitlab_get_project_memeber_role,
    llm_fuzzy_match,
    llm_ua_match,
    reddit_get_latest_comment_content_by_username,
    reddit_get_latest_comment_obj_by_username,
    reddit_get_parent_comment_username_of_latest_comment_by_username,
    reddit_get_post_url,
    shopping_get_latest_order_url,
    shopping_get_num_reviews,
    shopping_get_order_product_name_list,
    shopping_get_order_product_option,
    shopping_get_order_product_quantity,
    shopping_get_product_attributes,
    shopping_get_product_price,
    shopping_get_rating_as_percentage,
    shopping_get_sku_latest_review_author,
    shopping_get_sku_latest_review_rating,
    shopping_get_sku_latest_review_text,
)

Trajectory = list[Union[Action, StateInfo]]


# ==================== Unified resource blocking script ====================
RESOURCE_BLOCKING_SCRIPT = """
(function() {
    // Prevent duplicate injection
    if (window.__evaluator_blocking_injected__) {
        console.log('[Evaluator] Blocking script already injected');
        return;
    }
    window.__evaluator_blocking_injected__ = true;

    // Remove font rules
    try {
        const sheets = Array.from(document.styleSheets);
        sheets.forEach(sheet => {
            try {
                const rules = Array.from(sheet.cssRules || []);
                rules.forEach((rule, idx) => {
                    if (rule instanceof CSSFontFaceRule) {
                        sheet.deleteRule(idx);
                    }
                });
            } catch(e) {
                // Cross-origin stylesheets will throw an exception, ignore
            }
        });
    } catch(e) {
        console.log('Failed to remove font rules:', e);
    }

    // Force system fonts
    if (!document.getElementById('__evaluator_font_override__')) {
        const style = document.createElement('style');
        style.id = '__evaluator_font_override__';
        style.textContent = '* { font-family: Arial, sans-serif !important; }';
        document.head.appendChild(style);
    }

    // Mock font API
    if (document.fonts) {
        document.fonts.ready = Promise.resolve(document.fonts);
        document.fonts.check = () => true;
        document.fonts.load = () => Promise.resolve([]);
    }

    // Replace Gravatar images
    const replaceGravatars = () => {
        const images = document.querySelectorAll('img[src*="gravatar.com"]');
        images.forEach(img => {
            img.src = 'data:image/svg+xml,<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48"><rect fill="%23ccc" width="48" height="48"/></svg>';
        });
    };

    // Execute immediately
    replaceGravatars();

    // Set up DOM observer (only once)
    if (!window.__evaluator_observer__) {
        window.__evaluator_observer__ = new MutationObserver(() => {
            replaceGravatars();
        });

        if (document.body) {
            window.__evaluator_observer__.observe(document.body, {
                childList: true,
                subtree: true,
                attributes: true,
                attributeFilter: ['src']
            });
        }
    }
})();
"""


def inject_resource_blocking(page):
    """Unified resource blocking script injection function"""
    try:
        page.evaluate(RESOURCE_BLOCKING_SCRIPT)
        print(f"[Evaluator] Blocking script injected for {page.url}")
    except Exception as e:
        print(f"[Evaluator] Failed to inject blocking script: {e}")


def setup_eval_page_route(page, context_has_interceptor=False):
    """Set up route interceptor for eval_page"""
    if context_has_interceptor:
        print("[Evaluator] eval_page inherits context-level interceptor")
        return

    # Fallback: manually set up interceptor
    print("[Evaluator] WARNING: Context interceptor not found, using fallback")

    def route_handler(route):
        url = route.request.url
        resource_type = route.request.resource_type

        # Block font files
        if resource_type == "font" or any(ext in url for ext in ['.woff', '.woff2', '.ttf', '.otf', '.eot']):
            route.abort()
            return

        # Block known slow domains
        blocked_domains = [
            "fonts.googleapis.com",
            "fonts.gstatic.com",
            "gravatar.com",
            "google-analytics.com",
            "googletagmanager.com",
            "facebook.net",
            "doubleclick.net",
            "cdn.jsdelivr.net",
            "unpkg.com",
        ]
        
        if any(domain in url for domain in blocked_domains):
            route.abort()
            return
        
        route.continue_()
    
    try:
        page.route("**/*", route_handler)
        print("[Evaluator] Resource blocking enabled for eval_page (fallback)")
    except Exception as e:
        print(f"[Evaluator] Failed to setup resource blocking: {e}")
def contains_word(text, target):
    pattern = r'\b' + re.escape(target) + r'\b'
    return bool(re.search(pattern, text))


def load_config(config_path: Union[Path, str, dict]) -> dict:
    """Load configuration from file path or return if already a dict"""
    if isinstance(config_path, (str, Path)):
        with open(config_path, "r") as f:
            return json.load(f)
    elif isinstance(config_path, dict):
        return config_path
    else:
        raise ValueError(f"config_path must be str, Path, or dict, got {type(config_path)}")


def replace_port_in_dict(data, site_type, old_port=9999, new_port=None, assist_port=None, assist_old_port=5000):
    """Recursively replace port numbers in a dict/list (only when site_type is reddit)"""
    if new_port is None:
        return data
    
    if isinstance(data, dict):
        return {k: replace_port_in_dict(v, site_type, old_port, new_port, assist_port, assist_old_port) for k, v in data.items()}
    elif isinstance(data, list):
        return [replace_port_in_dict(item, site_type, old_port, new_port, assist_port, assist_old_port) for item in data]
    elif isinstance(data, str):
        data = data.replace(f":{old_port}", f":{new_port}")
        if assist_port is not None:
            data = data.replace(f":{assist_old_port}", f":{assist_port}")
        return data
    else:
        return data


@beartype
class Evaluator(object):
    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        self.eval_tag = eval_tag
        self.site_type = site_type
        self.site_port = site_port
        self.assist_port = assist_port

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage
    ) -> float:
        raise NotImplementedError

    @staticmethod
    def get_last_action(trajectory: Trajectory) -> Action:
        try:
            is_bearable(trajectory[-1], Action)
            last_action = trajectory[-1]
        except Exception:
            raise ValueError(
                "The last element of trajectory should be an action, add a fake stop action if needed"
            )

        return last_action  # type: ignore[return-value]

    @staticmethod
    def get_last_state(trajectory: Trajectory) -> StateInfo:
        try:
            is_bearable(trajectory[-2], StateInfo)
            last_state = trajectory[-2]
        except Exception:
            raise ValueError(
                "The second last element of trajectory should be a state, add a fake stop action if needed"
            )

        return last_state  # type: ignore[return-value]


@beartype
class NumericEvaluator(Evaluator):
    """Check if the numerical relationship is correct"""

    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        super().__init__(eval_tag, site_type, site_port, assist_port)

    @staticmethod
    @beartype
    def str_2_int(s: str) -> Optional[int]:
        try:
            s = s.strip()
            if "," in s:
                s = s.replace(",", "")

            return int(s)
        except ValueError:
            # Return None if the string cannot be converted to int
            print(f"[NumericEvaluator error]: Cannot convert {s} to int")
            return None

    @staticmethod
    @beartype
    def compare_inequality(
        value: Union[int, float], inequality: str, tol: float = 1e-8
    ) -> bool:
        """
        Compare a value (int or float) against an inequality string.

        Args:
        - value (int/float): The value to be compared.
        - inequality (str): Inequality in the form of "< 700", ">= 300", etc.
        - tol (float): Tolerance for floating point comparisons.

        Returns:
        - bool: True if the value satisfies the inequality, False otherwise.
        """
        # Extract the operator and the number from the inequality string
        ops = {
            "<=": lambda x, y: x <= y + tol,
            ">=": lambda x, y: x >= y - tol,
            "==": lambda x, y: abs(x - y) <= tol,
            "<": lambda x, y: x < y + tol,
            ">": lambda x, y: x > y - tol,
        }

        for op, func in ops.items():
            if op in inequality:
                _, num = inequality.split(op)
                return func(value, float(num.strip()))

        raise ValueError(f"Invalid inequality string: {inequality}")


@beartype
class StringEvaluator(Evaluator):
    """Check whether the answer is correct with:
    exact match: the answer is exactly the same as the reference answer
    must include: each phrase in the reference answer must be included in the answer
    fuzzy match: the answer is similar to the reference answer, using LLM judge"""

    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        super().__init__(eval_tag, site_type, site_port, assist_port)

    @staticmethod
    @beartype
    def clean_answer(answer: str) -> str:
        if answer.startswith("'") and answer.endswith("'"):
            answer = answer[1:-1]
        elif answer.startswith('"') and answer.endswith('"'):
            answer = answer[1:-1]
        return answer.lower()

    @staticmethod
    @beartype
    def exact_match(ref: str, pred: Union[str, int]) -> float:
        if isinstance(pred, int):
            pred = str(pred)
        return float(
            StringEvaluator.clean_answer(pred)
            == StringEvaluator.clean_answer(ref)
        )

    @staticmethod
    @beartype
    def must_include(ref: str, pred: str) -> float:
        ref = ref.replace("\n", "\n ")
        clean_ref = StringEvaluator.clean_answer(ref)
        clean_pred = StringEvaluator.clean_answer(pred)
        if len(clean_ref) == 1:
            result = float(contains_word(clean_pred, clean_ref))
        else:
            result = float(clean_ref in clean_pred)
        print(clean_pred, clean_ref)
        print(f"Result: {result}")
        return result

    @staticmethod
    @beartype
    def must_exclude(ref: str, pred: str) -> float:
        """Returns 1 if pred is not in ref, and 0 otherwise"""
        clean_ref = StringEvaluator.clean_answer(ref)
        clean_pred = StringEvaluator.clean_answer(pred)
        # tokenize the answer if the ref is a single word
        # prevent false positive (e.g, 0)
        if len(word_tokenize(clean_ref)) == 1:
            tok_pred = word_tokenize(clean_pred)
            return float(clean_ref not in tok_pred)
        else:
            return float(clean_ref not in clean_pred)

    @staticmethod
    @beartype
    def fuzzy_match(ref: str, pred: str, intent: str) -> float:
        return llm_fuzzy_match(pred, ref, intent)

    @staticmethod
    @beartype
    def ua_match(ref: str, pred: str, intent: str) -> float:
        return llm_ua_match(pred, ref, intent)

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage | None = None
    ) -> float:
        configs = load_config(config_file)
        # Port replacement
        if self.site_type == "reddit":
            configs = replace_port_in_dict(configs, self.site_type, 9999, self.site_port, self.assist_port)
        elif self.site_type == "gitlab":
            configs = replace_port_in_dict(configs, self.site_type, 8023, self.site_port, self.assist_port)
        elif self.site_type == "shopping":   
            configs = replace_port_in_dict(configs, self.site_type, 7770, self.site_port, self.assist_port)
        last_action = self.get_last_action(trajectory)
        pred = self.clean_answer(last_action["answer"])

        score = 1.0
        for approach, value in configs["eval"]["reference_answers"].items():
            match approach:
                case "exact_match":
                    score *= self.exact_match(ref=value, pred=pred)
                case "required_values":
                    required_values = value
                    assert isinstance(required_values, list)
                    pred = NumericEvaluator.str_2_int(pred)
                    if pred is None:
                        score = 0.0
                    else:
                        for v in required_values:
                            value_or = v.split(" |OR| ")
                            score *= any(
                                [
                                    NumericEvaluator.compare_inequality(
                                        pred, value
                                    )
                                    for value in value_or
                                ]
                            )
                case "must_include":
                    assert isinstance(value, list)
                    for must_value in value:
                        value_or = must_value.split(" |OR| ")
                        score *= any([self.must_include(ref=v, pred=pred) for v in value_or])
                case "must_exclude":
                    assert isinstance(value, list)
                    for must_excl_value in value:
                        score *= self.must_exclude(
                            ref=must_excl_value, pred=pred
                        )
                case "one_of":
                    assert isinstance(value, list)
                    found = False
                    for one_of_value in value:
                        one_of_value = self.clean_answer(one_of_value)
                        if one_of_value in pred:
                            found = True
                            break
                    score = score * found
                case "fuzzy_match":
                    intent = configs["intent"]
                    if value == "N/A":
                        # if the instruction only asks the model to generate N/A when encountering an unachievable task
                        # without more concrete reasons
                        score *= self.exact_match(ref=value, pred=pred)
                        # if the instruction also asks the model to generate the reason why the task is unachievable
                        # this should be the default as it will prevent false positive N/A`
                        if score != 1:
                            score = 1.0 * self.ua_match(
                                intent=configs["intent"],
                                ref=configs["eval"]["string_note"],
                                pred=pred,
                            )
                    else:
                        assert isinstance(value, list)
                        for reference in value:
                            score *= self.fuzzy_match(
                                ref=reference, pred=pred, intent=intent
                            )
        return score


@beartype
class StringSoftEvaluator(Evaluator):
    """Use text generation metrics such as BLEU, ROUGE, etc. to evaluate the answer"""

    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        super().__init__(eval_tag, site_type, site_port, assist_port)

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage | None = None
    ) -> float:
        configs = load_config(config_file)
        # Port replacement
        if self.site_type == "reddit":
            configs = replace_port_in_dict(configs, self.site_type, 9999, self.site_port, self.assist_port)
        elif self.site_type == "gitlab":
            configs = replace_port_in_dict(configs, self.site_type, 8023, self.site_port, self.assist_port)
        elif self.site_type == "shopping":   
            configs = replace_port_in_dict(configs, self.site_type, 7770, self.site_port, self.assist_port)
        last_action = self.get_last_action(trajectory)
        pred = last_action["answer"]
        ref = configs["eval"]["reference_answers"]
        # rouge
        m = evaluate.load("rouge")
        rouge = m.compute(predictions=[pred], references=[ref])
        return float(rouge["rouge1"])


@beartype
class URLExactEvaluator(Evaluator):
    """Check whether the URL is exactly the same as of the reference URLs"""

    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        super().__init__(eval_tag, site_type, site_port, assist_port)

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage
    ) -> float:
        configs = load_config(config_file)
        # Port replacement
        if self.site_type == "reddit":
            configs = replace_port_in_dict(configs, self.site_type, 9999, self.site_port, self.assist_port)
        elif self.site_type == "gitlab":
            configs = replace_port_in_dict(configs, self.site_type, 8023, self.site_port, self.assist_port)
        elif self.site_type == "shopping":
            configs = replace_port_in_dict(configs, self.site_type, 7770, self.site_port, self.assist_port)

        def clean_url(url: str) -> str:
            url = str(url)
            url = url.replace("localhost", "127.0.0.1")
            if url.endswith("/"):
                url = url[:-1]
            return url
        url = page.url
        pred = clean_url(url)
        ref_urls = configs["eval"]["reference_url"].split(" |OR| ")
        ref_urls = [clean_url(url) for url in ref_urls]
        matching_rule = configs["eval"].get("url_note", "EXACT")
        if matching_rule == "EXACT":
            if pred in ref_urls:
                return 1.0
            else:
                return 0.0
        elif matching_rule == "GOLD in PRED":
            if any([ref in pred for ref in ref_urls]):
                return 1.0
            else:
                return 0.0
        else:
            raise ValueError(f"Unknown matching rule: {matching_rule}")


@beartype
class HTMLContentExactEvaluator(Evaluator):
    """Check whether the contents appear in the page"""

    def __init__(self, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        super().__init__(eval_tag, site_type, site_port, assist_port)
        
    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage
    ) -> float:
        configs = load_config(config_file)
        # Port replacement
        if self.site_type == "reddit":
            configs = replace_port_in_dict(configs, self.site_type, 9999, self.site_port, self.assist_port)
        elif self.site_type == "gitlab":
            configs = replace_port_in_dict(configs, self.site_type, 8023, self.site_port, self.assist_port)
        elif self.site_type == "shopping":
            configs = replace_port_in_dict(configs, self.site_type, 7770, self.site_port, self.assist_port)
        targets = configs["eval"]["program_html"]
        
        # Create a new page object for evaluation without affecting the original page
        eval_page = None
        try:
            # If it is a real Page object, create a new page
            if isinstance(page, Page):
                eval_page = page.context.new_page()

                # Set up route interception (check if context has an interceptor)
                context_has_interceptor = hasattr(page.context, '_route_interceptor')
                setup_eval_page_route(eval_page, context_has_interceptor)

                # Navigate to the current page URL first
                current_url = page.url
                print(f"[Evaluator] Navigating to: {current_url}")

                # Try multiple navigation strategies
                navigation_success = False
                for attempt in range(3):
                    try:
                        if attempt == 0:
                            # First attempt: domcontentloaded
                            eval_page.goto(current_url, timeout=15000, wait_until="domcontentloaded")
                        elif attempt == 1:
                            # Second attempt: wait for commit only
                            eval_page.goto(current_url, timeout=10000, wait_until="commit")
                        else:
                            # Third attempt: commit + brief wait
                            eval_page.goto(current_url, timeout=8000, wait_until="commit")
                            eval_page.wait_for_timeout(1000)  # Wait 1 second for page to render

                        navigation_success = True
                        print(f"[Evaluator] Navigation successful on attempt {attempt + 1}")
                        break

                    except Exception as e:
                        print(f"[Evaluator] Navigation attempt {attempt + 1} failed: {type(e).__name__}: {str(e)}")
                        if attempt == 2:
                            # Last attempt also failed, but do not raise exception
                            print(f"[Evaluator] All navigation attempts failed, continuing anyway...")
                
                # Inject resource blocking script (using unified function)
                inject_resource_blocking(eval_page)

                time.sleep(1)
            else:
                # PseudoPage: use the original object directly
                eval_page = page

            score = 1.0
            for target_idx, target in enumerate(targets):
                print(f"[Evaluator] Processing target {target_idx + 1}/{len(targets)}")
                
                target_url: str = target["url"]  # which url to check
                if target_url.startswith("func"):
                    func = target_url.split("func:")[1]
                    func = func.replace("__last_url__", page.url)  # Use the original page's url
                    target_url = eval(func)

                locator: str = target["locator"]  # js element locator

                # navigate to that url
                if target_url != "last":
                    print(f"[Evaluator] Navigating to target URL: {target_url}")

                    # Try navigating to target URL with multiple fallbacks
                    navigation_success = False
                    for attempt in range(3):
                        try:
                            if attempt == 0:
                                # First attempt: domcontentloaded
                                eval_page.goto(target_url, timeout=15000, wait_until="domcontentloaded")
                            elif attempt == 1:
                                # Second attempt: commit
                                eval_page.goto(target_url, timeout=10000, wait_until="commit")
                            else:
                                # Third attempt: commit + brief wait
                                eval_page.goto(target_url, timeout=8000, wait_until="commit")
                                eval_page.wait_for_timeout(1000)

                            navigation_success = True
                            print(f"[Evaluator] Target navigation successful on attempt {attempt + 1}")
                            break

                        except Exception as e:
                            print(f"[Evaluator] Target navigation attempt {attempt + 1} failed: {type(e).__name__}: {str(e)}")
                            if attempt == 2:
                                # Last attempt also failed
                                print(f"[Evaluator] All navigation attempts to {target_url} failed")
                                # Do not raise exception, continue evaluation (page may be partially loaded)

                    # Inject script after navigation (using unified function)
                    if navigation_success:
                        inject_resource_blocking(eval_page)

                    # Wait for page to stabilize, reduce wait time
                    time.sleep(1)

                # empty, use the full page
                if not locator.strip():
                    try:
                        selected_element = eval_page.content()
                    except Exception as e:
                        print(f"[Evaluator] Failed to get page content: {e}")
                        selected_element = ""
                        
                # use JS to select the element
                elif locator.startswith("document.") or locator.startswith("[...document."):
                    if "prep_actions" in target:
                        try:
                            for prep_action in target["prep_actions"]:
                                eval_page.evaluate(f"() => {prep_action}")
                        except Exception as e:
                            print(f"[Evaluator] Prep action failed: {e}")
                            pass
                            
                    try:
                        selected_element = str(eval_page.evaluate(f"() => {locator}"))
                        if not selected_element:
                            selected_element = ""
                    except Exception as e:
                        print(f"[Evaluator] Element selection failed: {e}")
                        selected_element = ""
                        
                elif locator.startswith("lambda:"):
                    try:
                        locator = locator.lstrip("lambda:")
                        selected_element = eval_page.evaluate(locator)
                        if not selected_element:
                            selected_element = None
                    except Exception as e:
                        print(f"[Evaluator] Lambda evaluation failed: {e}")
                        selected_element = None
                        
                # run program to call API
                elif locator.startswith("func:"):
                    try:
                        func = locator.split("func:")[1]
                        func = func.replace("__page__", "eval_page")  # Use eval_page
                        selected_element = eval(func)
                    except Exception as e:
                        print(f"[Evaluator] Function execution failed: {e}")
                        selected_element = None
                else:
                    raise ValueError(f"Unknown locator: {locator}")

                # If the selected element is None, then the page is wrong
                if selected_element is None:
                    print(f"[Evaluator] Selected element is None, score = 0")
                    score = 0.0
                    break
            
                # Define known validation types
                known_types = {'exact_match', 'must_include', 'must_exclude', 'required_values', 'fuzzy_match'}
                # Verify that at least one known type is present
                if not any(k in target["required_contents"] for k in known_types):
                    raise ValueError(
                        f"Unknown required_contents: {target['required_contents'].keys()}"
                    )

                # Use separate if statements (multiple can execute simultaneously)
                if "exact_match" in target["required_contents"]:
                    required_contents = target["required_contents"]["exact_match"]
                    match_score = StringEvaluator.exact_match(
                        ref=required_contents, pred=selected_element
                    )
                    print(f"[Evaluator] Exact match score: {match_score}")
                    score *= match_score
                    
                if "must_include" in target["required_contents"]:
                    required_contents = target["required_contents"]["must_include"]
                    assert isinstance(required_contents, list)
                    for content in required_contents:
                        content_or = content.split(" |OR| ")
                        include_score = any(
                            [
                                StringEvaluator.must_include(
                                    ref=content, pred=selected_element
                                )
                                for content in content_or
                            ]
                        )
                        print(f"[Evaluator] Must include '{content}': {include_score}")
                        score *= include_score
                        
                if "must_exclude" in target["required_contents"]:
                    required_contents = target["required_contents"]["must_exclude"]
                    assert isinstance(required_contents, list)
                    for content in required_contents:
                        assert " |OR| " not in content
                        exclude_score = StringEvaluator.must_exclude(
                            content, pred=selected_element
                        )
                        print(f"[Evaluator] Must exclude '{content}': {exclude_score}")
                        score *= exclude_score
                        
                if "required_values" in target["required_contents"]:
                    required_values = target["required_contents"]["required_values"]
                    assert isinstance(required_values, list)
                    if isinstance(selected_element, str):
                        selected_element = NumericEvaluator.str_2_int(selected_element)
                    if selected_element is None:
                        print(f"[Evaluator] Failed to convert to numeric value")
                        score = 0.0
                    else:
                        for value in required_values:
                            value_or = value.split(" |OR| ")
                            value_score = any(
                                [
                                    NumericEvaluator.compare_inequality(
                                        selected_element, value
                                    )
                                    for value in value_or
                                ]
                            )
                            print(f"[Evaluator] Required value '{value}': {value_score}")
                            score *= value_score
                            
                if "fuzzy_match" in target["required_contents"]:
                    targets_str = target["required_contents"]["fuzzy_match"]
                    assert isinstance(targets_str, str)
                    targets_list = targets_str.split(" |OR| ")
                    for target_match in targets_list:
                        fuzzy_score = max(
                            [
                                StringEvaluator.fuzzy_match(
                                    ref=target_match,
                                    pred=selected_element,
                                    intent="NOT USED",
                                )
                            ]
                        )
                        print(f"[Evaluator] Fuzzy match '{target_match}': {fuzzy_score}")
                        score *= fuzzy_score

            print(f"[Evaluator] Final score: {score}")
            return score
            
        except Exception as e:
            print(f"[Evaluator] Unhandled error: {type(e).__name__}: {str(e)}")
            import traceback
            traceback.print_exc()
            return 0.0
            
        finally:
            # Close the newly created page object
            if eval_page is not None and isinstance(eval_page, Page) and eval_page != page:
                try:
                    eval_page.close()
                    print(f"[Evaluator] Closed evaluation page")
                except Exception as e:
                    print(f"[Evaluator] Failed to close evaluation page: {e}")


@beartype
class PageImageEvaluator(Evaluator):
    """Check whether the answer is correct by querying a vision model."""

    def __init__(self, captioning_fn, eval_tag: str = "", site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000):
        super().__init__(eval_tag, site_type, site_port, assist_port)
        self.captioning_fn = captioning_fn
        self.ssim_threshold = 0.8

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage | None = None
    ) -> float:
        configs = load_config(config_file)
        # Port replacement
        if self.site_type == "reddit":
            configs = replace_port_in_dict(configs, self.site_type, 9999, self.site_port, self.assist_port)
        elif self.site_type == "gitlab":
            configs = replace_port_in_dict(configs, self.site_type, 8023, self.site_port, self.assist_port)
        elif self.site_type == "shopping":   
            configs = replace_port_in_dict(configs, self.site_type, 7770, self.site_port, self.assist_port)
        # Create a new page object for evaluation
        eval_page = None
        try:
            # If it is a real Page object, create a new page
            if isinstance(page, Page):
                eval_page = page.context.new_page()

                # Set up route interception
                context_has_interceptor = hasattr(page.context, '_route_interceptor')
                setup_eval_page_route(eval_page, context_has_interceptor)

                # Navigate to the current page URL first
                try:
                    eval_page.goto(page.url, timeout=30000, wait_until="domcontentloaded")
                except Exception as e:
                    print(f"[Evaluator] Navigation failed: {e}")
                    # Try to reload or skip
                    try:
                        eval_page.goto(page.url, timeout=10000, wait_until="commit")
                    except:
                        pass

                # Inject resource blocking script
                inject_resource_blocking(eval_page)

                time.sleep(1)
            else:
                # PseudoPage: use the original object directly
                eval_page = page

            for query in configs["eval"]["page_image_query"]:
                locator: str = query["eval_image_class"]
                target_url: str = query["eval_image_url"]
                if target_url.startswith("func"):
                    func = target_url.split("func:")[1]
                    func = func.replace("__last_url__", page.url)  # Use the original page's url
                    target_url = eval(func)

                # navigate to that url
                if target_url != "last":
                    try:
                        eval_page.goto(target_url, timeout=15000, wait_until="domcontentloaded")
                    except:
                        try:
                            eval_page.goto(target_url, timeout=10000, wait_until="commit")
                        except:
                            pass

                    # Inject script after navigation
                    inject_resource_blocking(eval_page)
                    time.sleep(3)

                # empty, use the full page
                if not locator.strip():
                    images = eval_page.get_by_role("img").all()
                # use JS to select the element
                elif locator.startswith("."):
                    elements = eval_page.query_selector_all(locator)
                    images = []
                    for element in elements:
                        is_img = element.evaluate(
                            'element => element.tagName === "IMG"'
                        )
                        if is_img:
                            images.append(element)
                        else:
                            images.extend(element.query_selector_all("img"))
                else:
                    raise ValueError(f"Unknown locator: {locator}")

                if images == []:
                    return 0.0

                all_image_pixels = []
                for image in images:
                    try:
                        image_url = image.get_attribute("src")
                        if not image_url.startswith(
                            ("http://", "https://", "www.")
                        ):
                            image_url = urljoin(eval_page.url, image_url)
                        image = Image.open(
                            requests.get(image_url, stream=True).raw
                        )
                        all_image_pixels.append(image)
                    except Exception as e:
                        print("[WARNING]: ", e)

                score = 1.0
                if all_image_pixels == []:
                    return 0.0
                else:
                    eval_vqas = query.get("eval_vqa", [])
                    assert (
                        len(eval_vqas) > 0 or "eval_fuzzy_image_match" in query
                    ), "eval_vqa must have at least 2 questions or eval_fuzzy_image_match must be True"
                    for qa in eval_vqas:
                        question, answer = qa["question"], qa["answer"]
                        prompt = f"Q: {question} A:"
                        pred_ans = self.captioning_fn(
                            all_image_pixels, [prompt] * len(all_image_pixels)
                        )
                        score *= float(
                            any(
                                [answer.lower() in ans.lower() for ans in pred_ans]
                            )
                        )

                    if "eval_fuzzy_image_match" in query:
                        ssim_threshold = query.get(
                            "ssim_threshold", self.ssim_threshold
                        )
                        exact_match_imgs = query["eval_fuzzy_image_match"].split(
                            " |OR| "
                        )
                        all_exact_match_pixels = []

                        for exact_match_img in exact_match_imgs:
                            if exact_match_img.startswith("http"):
                                exact_match_pixels = Image.open(
                                    requests.get(exact_match_img, stream=True).raw
                                )
                            else:
                                exact_match_pixels = Image.open(exact_match_img)
                            all_exact_match_pixels.append(exact_match_pixels)

                        found_exact_match = False
                        for exact_match_pixels in all_exact_match_pixels:
                            for image_pixels in all_image_pixels:
                                ssim = image_utils.get_image_ssim(
                                    image_pixels, exact_match_pixels
                                )
                                if ssim > ssim_threshold:
                                    found_exact_match = True
                                    break
                        score *= float(found_exact_match)

            return score
            
        finally:
            # Close the newly created page object
            if eval_page is not None and isinstance(eval_page, Page) and eval_page != page:
                try:
                    eval_page.close()
                    print(f"[Evaluator] Closed evaluation page")
                except Exception as e:
                    print(f"[Evaluator] Failed to close evaluation page: {e}")


class EvaluatorComb:
    def __init__(self, evaluators: list[Evaluator], site_type: str = "reddit", site_port: int = 9999, assist_port: int = 5000) -> None:
        self.evaluators = evaluators
        self.site_type = site_type
        self.site_port = site_port
        self.assist_port = assist_port

    def __call__(
        self,
        trajectory: Trajectory,
        config_file: Union[Path, str, dict],
        page: Page | PseudoPage
    ) -> float:

        score = 1.0
        for evaluator in self.evaluators:
            cur_score = evaluator(trajectory, config_file, page)
            score *= cur_score

        return score


@beartype
def evaluator_router(
    config_file: Union[Path, str, dict], 
    captioning_fn=None, 
    site_type: str = "reddit",
    site_port: int = 9999,
    assist_port: int = 5000,
) -> EvaluatorComb:
    """Router to get the evaluator class"""
    configs = load_config(config_file)
    # Port replacement
    if site_type == "reddit":
        configs = replace_port_in_dict(configs, site_type, 9999, site_port, assist_port)
    elif site_type == "gitlab":
        configs = replace_port_in_dict(configs, site_type, 8023, site_port, assist_port)
    elif site_type == "shopping":   
        configs = replace_port_in_dict(configs, site_type, 7770, site_port, assist_port)
    eval_types = configs["eval"]["eval_types"]
    evaluators: list[Evaluator] = []
    
    for eval_type in eval_types:
        match eval_type:
            case "string_match":
                evaluators.append(StringEvaluator(site_type=site_type, site_port=site_port, assist_port=assist_port))
            case "url_match":
                evaluators.append(URLExactEvaluator(site_type=site_type, site_port=site_port, assist_port=assist_port))
            case "program_html":
                evaluators.append(HTMLContentExactEvaluator(site_type=site_type, site_port=site_port, assist_port=assist_port))
            case "page_image_query":
                evaluators.append(PageImageEvaluator(captioning_fn, site_type=site_type, site_port=site_port, assist_port=assist_port))
            case _:
                raise ValueError(f"eval_type {eval_type} is not supported")

    return EvaluatorComb(evaluators, site_type=site_type, site_port=site_port, assist_port=assist_port)
