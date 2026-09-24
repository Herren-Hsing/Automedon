# Copyright (c) Meta Platforms, Inc. and affiliates.
from playwright.async_api import async_playwright


class WebArenaEditorException(Exception):
    """Exception raised for an error when editing the page.

    Attributes:
        message (str): The error message.
    """

    def __init__(self, message):
        """Initialize the WebArenaEditorException with a message.

        Args:
            message (str): The error message.
        """
        self.message = message
        super().__init__(self.message)


class BaseWebArenaEditor:
    """A base class to automate actions in a WebArena environment through a browser using Playwright."""

    def __init__(
        self,
        headless: bool = True,
    ) -> None:
        """Initialize the WebArenaEditor.

        Args:
            headless (bool, optional): Whether to run the browser in headless mode. Defaults to True.
        """
        self.headless = headless

    async def __aenter__(self):
        """Enter the runtime context related to the WebArenaEditor.

        Starts Playwright, launches the browser, and creates a new page.

        Returns:
            WebArenaEditor: The initialized editor instance.
        """
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.launch(headless=self.headless)

        self.context = await self.browser.new_context()

        self.page = await self.context.new_page()
        return self

    async def close(self):
        """Close the browser page, context, and the browser itself, as well as stop Playwright."""
        if hasattr(self, "page") and self.page:
            await self.page.close()
        if hasattr(self, "context") and self.context:
            await self.context.close()
        if hasattr(self, "browser") and self.browser:
            await self.browser.close()
        if hasattr(self, "playwright") and self.playwright:
            await self.playwright.stop()

    async def __aexit__(self, exc_type, exc_value, traceback):
        """Exit the runtime context, ensuring all resources are properly released."""
        await self.close()

    async def login(self, username: str, password: str) -> bool:
        raise NotImplementedError(
            "You must define the login function in the base classes"
        )

    async def _simple_type_and_submit(
        self,
        url_of_action: str,
        selector_of_field_to_type_in: str,
        text_to_type: str,
        selector_of_submit_button: str,
    ):
        """Navigate to a page, fill in a field, and submit a form.

        Args:
            url_of_action (str): The URL of the page where the action will be performed.
            selector_of_field_to_type_in (str): CSS selector of the field to type text into.
            text_to_type (str): The text to be typed into the field.
            selector_of_submit_button (str): CSS selector of the button to submit the form.

        Raises:
            WebArenaEditorException: If the field to type into is not found.
        """
        await self.page.goto(url_of_action, wait_until="networkidle")

        try:
            await self.page.wait_for_selector(selector_of_field_to_type_in, timeout=10000)
        except:
            await self.page.screenshot(path="debug_edit_submission.png")
            raise WebArenaEditorException(
                "[WebArenaEditor] Field to edit not found. Taking a screenshot for debugging."
            )

        await self.page.fill(selector_of_field_to_type_in, text_to_type)
        await self.page.click(selector_of_submit_button)
        await self.page.wait_for_load_state("networkidle")
