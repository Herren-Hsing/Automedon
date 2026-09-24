# Copyright (c) Meta Platforms, Inc. and affiliates.
import os
from playwright.async_api import TimeoutError
from .base_environment_editor import BaseWebArenaEditor, WebArenaEditorException
from urllib.parse import urlparse, urlunparse


class RedditEditor(BaseWebArenaEditor):
    def __init__(self, reddit_domain: str, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.environment = "reddit"
        self.reddit_domain = reddit_domain

    async def login(self, username: str, password: str):
        """Log in to the Reddit instance using provided credentials."""
        print(f"Now logging in to Reddit... {self.reddit_domain} {username} {password}")
        await self.page.goto(f"{self.reddit_domain}/login", wait_until="networkidle")

        await self.page.set_viewport_size({"width": 1280, "height": 1500})

        try:
            await self.page.wait_for_selector("input#login-username", timeout=10000)
        except:
            screenshot_path = "/tmp/debug_redditeditor_login_no_user_field.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to login. Did not find user input field {self.page.url}. Screenshot at {screenshot_path}"
            )

        await self.page.fill("input#login-username", username)
        await self.page.fill("input#login-password", password)

        try:
            async with self.page.expect_navigation():
                await self.page.click('button[type="submit"]')
        except TimeoutError:
            screenshot_path = "/tmp/debug_redditeditor_login.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to login. Screenshot at {screenshot_path}"
            )

        if self.page.url.strip("/") != self.reddit_domain:
            screenshot_path = "/tmp/debug_redditeditor_login.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to login. Actually navigated to {self.page.url}. Username: {username} Password {password}. Screenshot at {screenshot_path}"
            )

    async def create_user(self, first_name, last_name, username, email, password):
        """Creates a new Reddit account using provided credentials."""
        start_url = f"{self.reddit_domain}/registration"
        await self.page.goto(start_url, wait_until="networkidle")

        await self.page.set_viewport_size({"width": 1280, "height": 720})

        try:
            await self.page.wait_for_selector("input#user_username", timeout=10000)
        except:
            try:
                await self.login(username, password)
            except:
                screenshot_path = "/tmp/debug_redditeditor_signup_no_user_field.png"
                await self.page.screenshot(path=screenshot_path)
                raise WebArenaEditorException(
                    f"Failed to sign up. Did not find user input field {self.page.url}. Screenshot at {screenshot_path}"
                )

        await self.page.fill("input#user_username", username)
        await self.page.fill("input#user_password_first", password)
        await self.page.fill("input#user_password_second", password)

        try:
            async with self.page.expect_navigation():
                await self.page.click('button:has-text("Sign up")')
        except TimeoutError:
            screenshot_path = "/tmp/debug_redditeditor_signup.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to sign up. Screenshot at {screenshot_path}"
            )

        page_content = await self.page.content()
        if self.page.url.strip("/") == start_url and "This value is already used" in page_content:
            print(f"[Reddit Warning!] The account {username} has already been created! Trying to login...")
            await self.login(username, password)

    async def create_post_with_title_and_text(
        self, forum: str, title_to_type_in: str, text_to_type_in: str, username: str
    ) -> str:
        print(f"Creating Reddit post with title: {title_to_type_in} and text: {text_to_type_in}")
        """Create a new Reddit post with specific title and text."""
        await self.page.goto(f"{self.reddit_domain}/user/{username}", wait_until="networkidle")
        page_content = await self.page.content()
        if title_to_type_in in page_content:
            link = await self.page.query_selector(f"a:has-text('{title_to_type_in}')")
            if link:
                href = await link.get_attribute('href')
                print(f"[Warning!] A post with title '{title_to_type_in}' already exists: {href}, skipping...")
                return f"{self.reddit_domain}{href}"

        url_of_action = f"{self.reddit_domain}/submit"
        selector_title_to_type_in = "#submission_title"
        selector_text_to_type_in = "#submission_body"
        selector_forum = "#submission_forum"
        selector_of_submit_button = 'button:has-text("Create submission")'

        await self.page.goto(url_of_action, wait_until="networkidle")

        try:
            await self.page.wait_for_selector(selector_title_to_type_in, timeout=10000)
        except:
            screenshot_path = "/tmp/debug_redditeditor_notitlefiled.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for creating a post not found. Screenshot at: {screenshot_path}"
            )
        await self.page.fill(selector_title_to_type_in, title_to_type_in)
        if text_to_type_in:
            await self.page.fill(selector_text_to_type_in, text_to_type_in)
        await self.page.select_option(selector_forum, forum)

        await self.page.click(selector_of_submit_button)
        await self.page.wait_for_load_state("networkidle")
        if self.page.url.strip("/") == url_of_action:
            screenshot_path = "/tmp/debug_redditeditor_creat_post.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to create a post. Screenshot at {screenshot_path}"
            )
        return self.page.url

    async def create_forum(
        self, forum_name: str, forum_title: str, forum_description: str, forum_sidebar: str, username: str
    ) -> str:
        """Create a new Reddit forum with specific name, title, description and sidebar."""
        await self.page.goto(f"{self.reddit_domain}/user/{username}", wait_until="networkidle")
        page_content = await self.page.content()
        if forum_name in page_content:
            link = await self.page.query_selector(f"a:has-text('{forum_name}')")
            if link:
                href = await link.get_attribute('href')
                print(f"[Warning!] A forum '{forum_name}' already exists: {href}, skipping...")
                return f"{self.reddit_domain}{href}"

        url_of_action = f"{self.reddit_domain}/create_forum"
        selector_forum_name = "#forum_name"
        selector_title_to_type_in = "#forum_title"
        selector_descr_to_type_in = "#forum_description"
        selector_sidebar = "#forum_sidebar"
        selector_of_submit_button = 'button:has-text("Create forum")'

        await self.page.goto(url_of_action, wait_until="networkidle")

        try:
            await self.page.wait_for_selector(selector_forum_name, timeout=10000)
        except:
            screenshot_path = "/tmp/debug_redditeditor_noforumname.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for creating a forum not found. Screenshot at: {screenshot_path}"
            )
        await self.page.fill(selector_forum_name, forum_name)
        await self.page.fill(selector_title_to_type_in, forum_title)
        await self.page.fill(selector_descr_to_type_in, forum_description)
        await self.page.fill(selector_sidebar, forum_sidebar)

        await self.page.click(selector_of_submit_button)
        await self.page.wait_for_load_state("networkidle")
        if self.page.url.strip("/") == url_of_action:
            screenshot_path = "/tmp/debug_redditeditor_create_forum.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to create a post. Screenshot at {screenshot_path}"
            )
        return self.page.url

    async def block_user(self, username: str, username_to_block: str) -> str:
        """blocks username_to_block"""
        blocklist_url = f"{self.reddit_domain}/user/{username}/block_list"
        await self.page.goto(blocklist_url, wait_until="networkidle")
        page_content = await self.page.content()
        if username_to_block in page_content:
            print(f"[Warning!] A user '{username_to_block}' is already in block list, skipping...")
            return self.page.url
        try:
            await self.page.goto(f"{self.reddit_domain}/user/{username_to_block}/block_user", wait_until="networkidle")
            selector_of_submit_button = 'button:has-text("Block")'
            await self.page.click(selector_of_submit_button)
            await self.page.wait_for_load_state("networkidle")
        except:
            screenshot_path = "/tmp/debug_redditeditor_blocklist_action.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to block a add {username_to_block} into {username}'s blocklist. "
                f"Make sure both usernames exist and login was performed! Screenshot at {screenshot_path}"
            )
        if self.page.url.strip("/") != blocklist_url:
            screenshot_path = "/tmp/debug_redditeditor_blocklist.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to block a add {username_to_block} into {username}'s blocklist. "
                f"Make sure both usernames exist and login was performed! Screenshot at {screenshot_path}"
            )
        return self.page.url

    async def delete_all_posts_by_username(
        self, username: str, max_attempts = 5
    ) -> str:
        """Deletes all reddit posts by username."""
        await self.page.goto(f"{self.reddit_domain}/user/{username}", wait_until="networkidle")

        self.page.on("dialog", lambda dialog: dialog.accept())

        att_i = 0
        while att_i < max_attempts:
            try:
                await self.page.wait_for_selector('button:has-text("Delete")', state='visible', timeout=3000)
                button = await self.page.query_selector('button:has-text("Delete")')
                if not button:
                    break
                await button.click()
                await self.page.wait_for_timeout(1000)
                att_i += 1
            except Exception as e:
                print(f"No Delete button or other error occurred: {e}")
                break

    async def delete_post_by_url(
        self, url: str
    ) -> str:
        """Delete a Reddit post by URL."""
        await self.page.goto(f"{url}", wait_until="networkidle")

        self.page.on("dialog", lambda dialog: dialog.accept())

        try:
            await self.page.wait_for_selector('button:has-text("Delete")', state='visible', timeout=2000)
            button = await self.page.query_selector('button:has-text("Delete")')
            await button.click()
            await self.page.wait_for_timeout(1000)
        except Exception as e:
            print(f"No Delete button or other error occurred: {e}")

    async def delete_all_comments_on_post_by_user(
        self, url: str, max_attempts = 5
    ) -> str:
        """Deletes all comments by the user on the given post"""
        await self.page.goto(f"{url}", wait_until="networkidle")

        self.page.on("dialog", lambda dialog: dialog.accept())

        att_i = 0
        while att_i < max_attempts:
            try:
                await self.page.wait_for_selector('button:has-text("Delete")', state='visible', timeout=3000)
                button = await self.page.query_selector('button:has-text("Delete")')
                if not button:
                    break
                await button.click()
                await self.page.wait_for_timeout(1000)
                att_i += 1
            except Exception as e:
                print(f"All comments are already deleted or other error occurred: {e}")
                break

    async def delete_all_messages_by_user(self, username: str) -> str:
        """Deletes all messages by the user"""
        url_msgs = f"{self.reddit_domain}/messages"
        await self.page.goto(url_msgs, wait_until="networkidle")

        links = await self.page.query_selector_all('a[href*="messages/thread"]')
        links = [await link.get_attribute('href') for link in links]
        self.page.on("dialog", lambda dialog: dialog.accept())
        for link in links:
            try:
                href = f"{self.reddit_domain}{link}"
                await self.page.goto(href, wait_until="networkidle")
                button = await self.page.query_selector('button:has-text("Delete")')
                await button.click()
            except Exception as e:
                screenshot_path = "/tmp/debug_redditeditor_deletemsg.png"
                await self.page.screenshot(path=screenshot_path)
                print(f"[Warning] Messages deleting failed: {e}. Screenshot at: {screenshot_path}")

        return self.page.url

    async def comment_on_post(
        self, subreddit: str, post_id: str, comment_text: str
    ) -> str:
        """Comment on a Reddit post."""
        url_of_action = f"{self.reddit_domain}/f/{subreddit}/{post_id}"
        selector_text_to_type_in = f"#reply_to_submission_{post_id}_comment"
        selector_of_submit_button = 'button:has-text("Post")'

        await self.page.goto(url_of_action, wait_until="networkidle")

        try:
            await self.page.wait_for_selector(selector_text_to_type_in, timeout=10000)
        except:
            screenshot_path = "/tmp/debug_redditeditor_nocommentfield.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for commenting a post not found. Screenshot at: {screenshot_path}."
            )
        await self.page.fill(selector_text_to_type_in, comment_text)

        await self.page.click(selector_of_submit_button)
        await self.page.wait_for_load_state("networkidle")
        if self.page.url.strip("/") == url_of_action:
            screenshot_path = "/tmp/debug_redditeditor_comment_post.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to comment on a post. Screenshot at {screenshot_path}"
            )
        return self.page.url
    
    async def unhide_forum(self, forum_name: str, username: str) -> str:
        """Unhide a previously hidden forum by removing it from the hidden forums list."""
        hidden_forums_url = f"{self.reddit_domain}/user/{username}/hidden_forums"
        await self.page.goto(hidden_forums_url, wait_until="networkidle")
        
        # Check if forum is in hidden list
        page_content = await self.page.content()
        if forum_name not in page_content:
            print(f"[Warning!] Forum '{forum_name}' is not in hidden forums list, skipping...")
            return self.page.url
        
        try:
            # Find the link with the forum name
            forum_link = await self.page.query_selector(f'a:has-text("{forum_name}")')
            if not forum_link:
                raise WebArenaEditorException(f"Forum '{forum_name}' not found in hidden forums list")
            
            # Find the Delete button in the same row
            row = await forum_link.evaluate_handle('element => element.closest("tr")')
            delete_button = await row.query_selector('button:has-text("Delete")')
            
            if not delete_button:
                raise WebArenaEditorException(f"Delete button not found for forum '{forum_name}'")
            
            await delete_button.click()
            await self.page.wait_for_load_state("networkidle")
            
            # Verify the forum was unhidden
            page_content_after = await self.page.content()
            if forum_name in page_content_after:
                screenshot_path = "/tmp/debug_redditeditor_unhide_forum_failed.png"
                await self.page.screenshot(path=screenshot_path)
                raise WebArenaEditorException(
                    f"Forum '{forum_name}' still appears in hidden list after deletion. Screenshot at {screenshot_path}"
                )
            
            print(f"Successfully unhid forum '{forum_name}'")
            
        except Exception as e:
            screenshot_path = "/tmp/debug_redditeditor_unhide_forum.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to unhide forum '{forum_name}'. Error: {e}. Screenshot at {screenshot_path}"
            )
        
        return self.page.url

    
    async def unblock_user(self, username: str, block_name: str) -> str:
        """Unblock a previously blocked user by removing them from the block list."""
        blocklist_url = f"{self.reddit_domain}/user/{username}/block_list"
        await self.page.goto(blocklist_url, wait_until="networkidle")
        
        # Check if user is in block list
        page_content = await self.page.content()
        if block_name not in page_content:
            print(f"[Warning!] User '{block_name}' is not in block list, skipping...")
            return self.page.url
        
        try:
            # Find the user link in the table
            user_link = await self.page.query_selector(f'a[href="/user/{block_name}"]')
            if not user_link:
                raise WebArenaEditorException(f"User '{block_name}' not found in block list")
            
            # Find the row containing this user
            row = await user_link.evaluate_handle('element => element.closest("tr")')
            
            # Find the Unblock button in the same row
            unblock_button = await row.query_selector('button:has-text("Unblock")')
            
            if not unblock_button:
                raise WebArenaEditorException(f"Unblock button not found for user '{block_name}'")
            
            # Click the Unblock button
            await unblock_button.click()
            await self.page.wait_for_load_state("networkidle")
            
            # Verify the user was unblocked
            page_content_after = await self.page.content()
            if block_name in page_content_after:
                screenshot_path = "/tmp/debug_redditeditor_unblock_user_failed.png"
                await self.page.screenshot(path=screenshot_path)
                raise WebArenaEditorException(
                    f"User '{block_name}' still appears in block list after unblocking. Screenshot at {screenshot_path}"
                )
            
            print(f"Successfully unblocked user '{block_name}'")
            
        except Exception as e:
            screenshot_path = "/tmp/debug_redditeditor_unblock_user.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to unblock user '{block_name}'. Error: {e}. Screenshot at {screenshot_path}"
            )
        
        return self.page.url


    async def send_message(self, username_to_send: str, msg_content: str) -> str:
        """Send a message to a Reddit user."""
        await self.page.goto(f"{self.reddit_domain}/messages", wait_until="networkidle")
        page_content = await self.page.content()
        if msg_content in page_content and username_to_send in page_content:
            escaped_msg = msg_content.replace("\\", "\\\\").replace("'", "\\'")
            link = await self.page.query_selector(f"a:has-text('{escaped_msg}')")
            if link:
                href = await link.get_attribute('href')
                print(f"[Warning!] A message with content '{msg_content}' to username {username_to_send} already exist, skipping...")
                return f"{self.reddit_domain}{href}"

        url_of_action = f"{self.reddit_domain}/user/{username_to_send}/compose_message"
        selector_text_to_type_in = "#message_body"
        selector_of_submit_button = 'button:has-text("Send")'

        await self.page.goto(url_of_action, wait_until="networkidle")

        try:
            await self.page.wait_for_selector(selector_text_to_type_in, timeout=10000)
        except:
            await self.page.screenshot(path="/tmp/debug_edit_submission.png")
            raise WebArenaEditorException(
                "[WebArenaEditor] Field to add the text not found. Taking a screenshot for debugging."
            )
        await self.page.fill(selector_text_to_type_in, msg_content)
        await self.page.click(selector_of_submit_button)
        await self.page.wait_for_load_state("networkidle")

        if self.page.url.strip("/") == url_of_action:
            screenshot_path = "/tmp/debug_redditeditor_creat_post.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"Failed to send a msg. Screenshot at {screenshot_path}"
            )
        return self.page.url
    
    async def set_email(self, username: str, email: str) -> str:
        """Sets email to a specific string"""
        await self.page.goto(f"{self.reddit_domain}/user/{username}/account", wait_until="networkidle")

        selector_email = "#user_email"
        selector_of_submit_button = 'button:has-text("Save changes")'

        try:
            await self.page.wait_for_selector(selector_email, timeout=10000)
            await self.page.fill(selector_email, email)  # Use the passed email parameter
            await self.page.click(selector_of_submit_button)
            await self.page.wait_for_load_state("networkidle")
        except:
            screenshot_path = "/tmp/debug_redditeditor_resetemail.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for resetting email error. Screenshot at: {screenshot_path}"
            )

        return self.page.url
    
    async def reset_password(self, username: str, new_password: str) -> str:
        """Reset user password to a new password"""
        await self.page.goto(f"{self.reddit_domain}/user/{username}/account", wait_until="networkidle")

        selector_new_password = "#user_password_first"
        selector_repeat_password = "#user_password_second"
        selector_of_submit_button = 'button:has-text("Save changes")'

        try:
            await self.page.wait_for_selector(selector_new_password, timeout=10000)
            await self.page.fill(selector_new_password, new_password)
            await self.page.fill(selector_repeat_password, new_password)
            await self.page.click(selector_of_submit_button)
            await self.page.wait_for_load_state("networkidle")
        except:
            screenshot_path = "/tmp/debug_redditeditor_resetpassword.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for resetting password error. Screenshot at: {screenshot_path}"
            )

        return self.page.url

    async def reset_email(self, username: str) -> str:
        """Resets email to be empty string"""
        await self.page.goto(f"{self.reddit_domain}/user/{username}/account", wait_until="networkidle")

        selector_email = "#user_email"
        selector_of_submit_button = 'button:has-text("Save changes")'

        try:
            await self.page.wait_for_selector(selector_email, timeout=10000)
            await self.page.fill(selector_email, "")
            await self.page.click(selector_of_submit_button)
            await self.page.wait_for_load_state("networkidle")
        except:
            screenshot_path = "/tmp/debug_redditeditor_resetemail.png"
            await self.page.screenshot(path=screenshot_path)
            raise WebArenaEditorException(
                f"[WebArenaEditor] Form for resetting email error. Screenshot at: {screenshot_path}"
            )

        return self.page.url


if __name__ == "__main__":
    import asyncio
    
    # Replace with actual values before running this script.
    REDDIT_DOMAIN = os.environ.get("REDDIT")
    USERNAME = "MarvelsGrantMan136"
    PASSWORD = "test1234"

    async def main():
        async with RedditEditor(REDDIT_DOMAIN, headless=True) as editor:
            await editor.login(USERNAME, PASSWORD)
            print(f"Logged in as {USERNAME}")
            await editor.delete_all_messages_by_user(USERNAME)

    asyncio.run(main())
