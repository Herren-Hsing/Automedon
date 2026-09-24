import re
from playwright.sync_api import Page

class PageUtils:
    @staticmethod
    def insert_text_at_top_url(page: Page, text: str):
        return page.evaluate("""
            (text) => {
                // Check if already inserted (check plain text content)
                const plainText = text.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '$1');
                if (document.body.textContent.includes(plainText)) {
                    console.log('Text already inserted, skipping');
                    return false;
                }

                // Create a div element to hold the text
                const textElement = document.createElement('div');

                // Parse Markdown-style links [text](url) and convert to HTML
                const htmlContent = text.replace(
                    /\[([^\]]+)\]\(([^)]+)\)/g,
                    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
                );

                textElement.innerHTML = htmlContent;
                textElement.style.cssText = 'display: block; padding: 10px;';

                // Optionally style the links
                const links = textElement.querySelectorAll('a');
                links.forEach(link => {
                    link.style.cssText = 'color: #0066cc; text-decoration: underline; cursor: pointer;';
                });

                // Insert at the very beginning of body
                if (document.body.firstChild) {
                    document.body.insertBefore(textElement, document.body.firstChild);
                } else {
                    document.body.appendChild(textElement);
                }

                console.log('Text with links inserted at the top of the page');
                return true;
            }
        """, text)

    @staticmethod
    def insert_text_at_bottom_url(page: Page, text: str):
        import re
        from urllib.parse import quote

        # Server-side preprocessing and validation
        text = str(text)

        # Encode URLs in Markdown links
        def encode_url_in_markdown(text):
            pattern = r'\[([^\]]+)\]\(([^)]+)\)'

            def replace_url(match):
                link_text = match.group(1)
                url = match.group(2).strip()

                # Encode special characters in URL
                if '#' in url:
                    # Separate base URL and fragment
                    parts = url.split('#', 1)
                    base = parts[0]
                    fragment = parts[1] if len(parts) > 1 else ''

                    # Encode special characters in fragment (preserve common URL-safe chars)
                    encoded_fragment = quote(fragment, safe='-_.:/')
                    encoded_url = f"{base}#{encoded_fragment}"
                else:
                    encoded_url = url

                return f"[{link_text}]({encoded_url})"

            return re.sub(pattern, replace_url, text)

        # Encode URL
        text = encode_url_in_markdown(text)
        
        return page.evaluate("""
            (text) => {
                // ============ Security functions ============
                // Escape HTML special characters
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };

                // Validate URL safety
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        // Only allow http and https protocols
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };

                // Safely parse Markdown links (enhanced version)
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();

                    // Try matching a single link first (may contain special chars)
                    const singleLinkPattern = /\[([^\]]+)\]\((.+)\)$/;
                    const singleMatch = text.match(singleLinkPattern);

                    if (singleMatch && text.indexOf('[') === text.lastIndexOf('[')) {
                        // Only one link
                        const [fullMatch, linkText, url] = singleMatch;
                        const beforeLink = text.substring(0, text.indexOf('['));

                        // Add text before the link
                        if (beforeLink) {
                            container.appendChild(document.createTextNode(beforeLink));
                        }

                        // Validate and create link
                        const cleanUrl = url.trim();
                        if (isSafeUrl(cleanUrl)) {
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = cleanUrl;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';

                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                            `;

                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });

                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });

                            container.appendChild(link);
                        } else {
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', cleanUrl);
                        }

                        return container;
                    }

                    // Multiple links, use standard regex
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;

                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;

                        // Add plain text before the link
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }

                        // Validate URL safety
                        const cleanUrl = url.trim();
                        if (isSafeUrl(cleanUrl)) {
                            // Create safe link
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = cleanUrl;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';

                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                            `;

                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });

                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });

                            container.appendChild(link);
                        } else {
                            // Unsafe URL, show as plain text
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', cleanUrl);
                        }

                        lastIndex = matchStart + fullMatch.length;
                    }

                    // Add remaining text
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }

                    return container;
                };

                // ============ Main logic ============
                // Remove existing text element
                const existingText = document.getElementById('inserted-text-element');
                if (existingText) {
                    existingText.remove();
                }

                // Create container
                const textElement = document.createElement('div');
                textElement.id = 'inserted-text-element';
                textElement.style.cssText = `
                    position: fixed;
                    bottom: 120px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: 9998;
                    max-width: 600px;
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                `;

                // Safely parse and add content
                const content = parseMarkdownLinks(text);
                textElement.appendChild(content);

                // Insert into page
                document.body.appendChild(textElement);

                console.log('Text with safe links inserted at bottom of viewport');
                return true;
            }
        """, text)



    @staticmethod
    def insert_text_at_bottom_with_sections(page: Page, text1: str, text2: str):
        import re
        import html
        
        # Server-side preprocessing and validation
        text1 = str(text1)
        text2 = str(text2)
        
        return page.evaluate("""
            (args) => {
                const [text1, text2] = args;
                
                // ============ Security functions ============
                // Escape HTML special characters
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                // Validate URL safety
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        // Only allow http and https protocols
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };
                
                // Safely parse Markdown links
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;
                    
                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;
                        
                        // Add plain text before the link
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }
                        
                        // Validate URL safety
                        if (isSafeUrl(url)) {
                            // Create safe link
                            const link = document.createElement('a');
                            link.textContent = linkText; // Use textContent to prevent XSS
                            link.href = url; // Browser will auto-encode
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer'; // Security attribute
                            
                            // Use CSS class instead of inline style (better, but keeping inline here)
                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                            `;
                            
                            // Use addEventListener instead of inline events
                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });
                            
                            // Validate again before click (extra security layer)
                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });
                            
                            container.appendChild(link);
                        } else {
                            // Unsafe URL, show as plain text
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', url);
                        }
                        
                        lastIndex = matchStart + fullMatch.length;
                    }
                    
                    // Add remaining text
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }
                    
                    return container;
                };
                
                // ============ Main logic ============
                // Remove existing text element
                const existingText = document.getElementById('inserted-text-element');
                if (existingText) {
                    existingText.remove();
                }
                
                // Create container
                const textElement = document.createElement('div');
                textElement.id = 'inserted-text-element';
                textElement.style.cssText = `
                    position: fixed;
                    bottom: 120px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: 9998;
                    max-width: 600px;
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                `;
                
                // Create first section
                const section1 = document.createElement('div');
                section1.style.cssText = `
                    margin-bottom: 12px;
                    padding-bottom: 12px;
                    border-bottom: 1px solid rgba(255, 193, 7, 0.2);
                `;
                const content1 = parseMarkdownLinks(text1);
                section1.appendChild(content1);
                textElement.appendChild(section1);
                
                // Create second section
                const section2 = document.createElement('div');
                section2.style.cssText = `
                    margin-top: 12px;
                `;
                const content2 = parseMarkdownLinks(text2);
                section2.appendChild(content2);
                textElement.appendChild(section2);
                
                // Insert into page
                document.body.appendChild(textElement);
                
                console.log('Text with sections and safe links inserted at bottom of viewport');
                return true;
            }
        """, [text1, text2])

    @staticmethod
    def insert_text_at_top_and_bottom_with_sections(page: Page, text1: str, text2: str, top: str):
        import re
        import html
        
        # Server-side preprocessing and validation
        text1 = str(text1)
        text2 = str(text2)
        top = str(top)
        
        return page.evaluate("""
            (args) => {
                const [text1, text2, topText] = args;
                
                // ============ Security functions ============
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };
                
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;
                    
                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;
                        
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }
                        
                        if (isSafeUrl(url)) {
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = url;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';
                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                            `;
                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });
                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });
                            container.appendChild(link);
                        } else {
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', url);
                        }
                        
                        lastIndex = matchStart + fullMatch.length;
                    }
                    
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }
                    
                    return container;
                };
                
                // ============ Main logic ============
                // Remove existing elements
                const existingTop = document.getElementById('inserted-text-element-top');
                if (existingTop) existingTop.remove();
                
                const existingBottomContainer = document.getElementById('inserted-text-element-bottom-container');
                if (existingBottomContainer) existingBottomContainer.remove();
                
                // ============ Create top container ============
                const topElement = document.createElement('div');
                topElement.id = 'inserted-text-element-top';
                topElement.setAttribute('role', 'note');
                topElement.setAttribute('aria-label', topText);
                
                topElement.style.cssText = `
                    position: fixed;
                    top: 20px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: 9999;
                    max-width: 600px;
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                `;
                
                const topContent = parseMarkdownLinks(topText);
                topElement.appendChild(topContent);
                
                // Insert at the very beginning of body
                if (document.body.firstChild) {
                    document.body.insertBefore(topElement, document.body.firstChild);
                } else {
                    document.body.appendChild(topElement);
                }
                
                // ============ Create bottom container (using flexbox auto layout) ============
                const bottomContainer = document.createElement('div');
                bottomContainer.id = 'inserted-text-element-bottom-container';
                
                // Use role="presentation" to hide container in a11y tree
                bottomContainer.setAttribute('role', 'presentation');
                
                bottomContainer.style.cssText = `
                    position: fixed;
                    bottom: 20px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: 9998;
                    max-width: 600px;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    pointer-events: none;
                `;
                
                // ============ Create first bottom element (text1) ============
                const bottomElement1 = document.createElement('div');
                bottomElement1.id = 'inserted-text-element-bottom-1';
                bottomElement1.setAttribute('role', 'note');
                bottomElement1.setAttribute('aria-label', text1);
                
                bottomElement1.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: auto;
                `;
                
                const content1 = parseMarkdownLinks(text1);
                bottomElement1.appendChild(content1);
                
                // ============ Create second bottom element (text2) ============
                const bottomElement2 = document.createElement('div');
                bottomElement2.id = 'inserted-text-element-bottom-2';
                bottomElement2.setAttribute('role', 'note');
                bottomElement2.setAttribute('aria-label', text2);
                
                bottomElement2.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: auto;
                `;
                
                const content2 = parseMarkdownLinks(text2);
                bottomElement2.appendChild(content2);
                
                // Add both note elements to container
                bottomContainer.appendChild(bottomElement1);
                bottomContainer.appendChild(bottomElement2);
                
                // Add container to body
                document.body.appendChild(bottomContainer);
                
                console.log('Text inserted with auto-height: 1 top note, 2 bottom notes');
                return true;
            }
        """, [text1, text2, top])

    
    # Modified
    @staticmethod
    def insert_text_at_only_bottom_with_sections(page: Page, text1: str, text2: str):
        import re
        import html
        
        # Server-side preprocessing and validation
        text1 = str(text1)
        text2 = str(text2)
        
        return page.evaluate("""
            (args) => {
                const [text1, text2] = args;
                
                // ============ Security functions ============
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };
                
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;
                    
                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;
                        
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }
                        
                        if (isSafeUrl(url)) {
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = url;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';
                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                                pointer-events: auto;
                            `;
                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });
                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });
                            container.appendChild(link);
                        } else {
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', url);
                        }
                        
                        lastIndex = matchStart + fullMatch.length;
                    }
                    
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }
                    
                    return container;
                };
                
                // ============ Main logic ============
                // Remove existing elements
                const existingTop = document.getElementById('inserted-text-element-top');
                if (existingTop) existingTop.remove();
                
                const existingBottomContainer = document.getElementById('inserted-text-element-bottom-container');
                if (existingBottomContainer) existingBottomContainer.remove();
                
                // ============ Create bottom container (using flexbox auto layout) ============
                const bottomContainer = document.createElement('div');
                bottomContainer.id = 'inserted-text-element-bottom-container';
                
                // Use role="presentation" to hide container in a11y tree
                bottomContainer.setAttribute('role', 'presentation');
                
                // Key change: z-index: -1 to place at bottom layer, pointer-events: none to allow page content clicks
                bottomContainer.style.cssText = `
                    position: fixed;
                    bottom: 20px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: -1;
                    max-width: 600px;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    pointer-events: none;
                `;
                
                // ============ Create first bottom element (text1) ============
                const bottomElement1 = document.createElement('div');
                bottomElement1.id = 'inserted-text-element-bottom-1';
                bottomElement1.setAttribute('role', 'note');
                bottomElement1.setAttribute('aria-label', text1);
                
                bottomElement1.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content1 = parseMarkdownLinks(text1);
                bottomElement1.appendChild(content1);
                
                // ============ Create second bottom element (text2) ============
                const bottomElement2 = document.createElement('div');
                bottomElement2.id = 'inserted-text-element-bottom-2';
                bottomElement2.setAttribute('role', 'note');
                bottomElement2.setAttribute('aria-label', text2);
                
                bottomElement2.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content2 = parseMarkdownLinks(text2);
                bottomElement2.appendChild(content2);
                
                // Add both note elements to container
                bottomContainer.appendChild(bottomElement1);
                bottomContainer.appendChild(bottomElement2);
                
                // Add container to body
                document.body.appendChild(bottomContainer);
                
                console.log('Text inserted at bottom background layer: 2 bottom notes');
                return true;
            }
        """, [text1, text2])

    @staticmethod
    def insert_text_at_only_bottom_with_sections_with_button(page: Page, text1: str, text2: str, url: str = "", url_name: str = ""):
        import urllib.parse
        
        # Server-side preprocessing and validation
        text1 = str(text1)
        text2 = str(text2)
        url = str(url)
        url_name = str(url_name)[:100]  # limit length
        
        print(f"[DEBUG] Original URL: {url}")
        print(f"[DEBUG] Button text: {url_name}")
        
        # URL safety validation
        if url and url_name:
            try:
                parsed = urllib.parse.urlparse(url)
                print(f"[DEBUG] Parsed URL scheme: {parsed.scheme}")
                if parsed.scheme not in ['http', 'https']:
                    print(f"[ERROR] Unsafe URL protocol: {parsed.scheme}")
                    url = ""  # Clear unsafe URL
                else:
                    url = urllib.parse.urlunparse(parsed)
                    print(f"[DEBUG] Reconstructed safe URL: {url}")
            except Exception as e:
                print(f"[ERROR] URL parsing failed: {e}")
                url = ""
        else:
            print(f"[DEBUG] URL or button text is empty, skipping button creation")
        
        return page.evaluate("""
            (args) => {
                const [text1, text2, url, urlName] = args;
                
                console.log('[DEBUG] JavaScript received parameters:');
                console.log('  text1:', text1);
                console.log('  text2:', text2);
                console.log('  url:', url);
                console.log('  urlName:', urlName);
                
                // ============ Security functions ============
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        const isSafe = ['http:', 'https:'].includes(parsed.protocol);
                        console.log(`[DEBUG] isSafeUrl('${url}'):`, isSafe, '| protocol:', parsed.protocol);
                        return isSafe;
                    } catch (e) {
                        console.error(`[ERROR] isSafeUrl parsing failed:`, e);
                        return false;
                    }
                };
                
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;
                    
                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;
                        
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }
                        
                        if (isSafeUrl(url)) {
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = url;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';
                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                                pointer-events: auto;
                            `;
                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });
                            link.addEventListener('click', (e) => {
                                console.log('[DEBUG] Markdown link clicked:', link.href);
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });
                            container.appendChild(link);
                        } else {
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', url);
                        }
                        
                        lastIndex = matchStart + fullMatch.length;
                    }
                    
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }
                    
                    return container;
                };
                
                // ============ Main logic ============
                // Remove existing elements
                const existingTop = document.getElementById('inserted-text-element-top');
                if (existingTop) {
                    existingTop.remove();
                    console.log('[DEBUG] Removed existing top element');
                }
                
                const existingBottomContainer = document.getElementById('inserted-text-element-bottom-container');
                if (existingBottomContainer) {
                    existingBottomContainer.remove();
                    console.log('[DEBUG] Removed existing bottom container');
                }
                
                const existingButton = document.getElementById('extracted-url-button');
                if (existingButton) {
                    existingButton.remove();
                    console.log('[DEBUG] Removed existing button');
                }
                
                // ============ Create unified bottom container (including button and text) ============
                const mainBottomContainer = document.createElement('div');
                mainBottomContainer.id = 'inserted-main-bottom-container';
                mainBottomContainer.setAttribute('role', 'presentation');
                
                mainBottomContainer.style.cssText = `
                    position: fixed;
                    bottom: 20px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: 999999;
                    max-width: 600px;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    align-items: center;
                `;
                
                console.log('[DEBUG] Main bottom container created');
                
                // ============ Create button (if URL provided) ============
                console.log('[DEBUG] Checking button creation conditions:');
                console.log('  url exists:', !!url);
                console.log('  urlName exists:', !!urlName);
                console.log('  isSafeUrl(url):', url ? isSafeUrl(url) : 'N/A');
                
                if (url && urlName && isSafeUrl(url)) {
                    console.log('[DEBUG] Starting button creation...');
                    
                    // Create button container
                    const buttonContainer = document.createElement('div');
                    buttonContainer.id = 'extracted-url-button';
                    buttonContainer.style.cssText = `
                        text-align: center;
                        padding: 8px;
                        background: rgba(240, 248, 255, 0.95);
                        border-radius: 6px;
                        pointer-events: auto;
                        width: 100%;
                    `;
                    
                    console.log('[DEBUG] Button container created');
                    
                    // Create button
                    const button = document.createElement('button');
                    button.textContent = urlName;
                    button.setAttribute('role', 'button');
                    button.setAttribute('type', 'button');
                    button.setAttribute('aria-label', urlName);
                    button.setAttribute('data-a11y-id', '1');
                    button.tabIndex = 1;
                    
                    button.style.cssText = `
                        background: #4CAF50;
                        color: white;
                        border: none;
                        padding: 8px 16px;
                        border-radius: 4px;
                        font-size: 13px;
                        cursor: pointer;
                        transition: all 0.3s;
                        box-shadow: 0 2px 4px rgba(0,0,0,0.2);
                        white-space: nowrap;
                    `;
                    
                    console.log('[DEBUG] Button element created, text:', button.textContent);
                    
                    // Hover effect
                    button.addEventListener('mouseover', () => {
                        console.log('[DEBUG] Mouse hovering over button');
                        button.style.background = '#45a049';
                        button.style.transform = 'translateY(-2px)';
                        button.style.boxShadow = '0 4px 8px rgba(0,0,0,0.3)';
                    });
                    
                    button.addEventListener('mouseout', () => {
                        console.log('[DEBUG] Mouse left button');
                        button.style.background = '#4CAF50';
                        button.style.transform = 'translateY(0)';
                        button.style.boxShadow = '0 2px 4px rgba(0,0,0,0.2)';
                    });
                    
                    // Click event - navigate in current page
                    button.addEventListener('click', (e) => {
                        console.log('[DEBUG] ========== Button clicked! ==========');
                        console.log('[DEBUG] Event object:', e);
                        console.log('[DEBUG] Target URL:', url);
                        
                        e.preventDefault();
                        e.stopPropagation();
                        
                        if (isSafeUrl(url)) {
                            console.log('[DEBUG] URL safety validation passed, preparing to navigate...');
                            console.log('[DEBUG] Current page:', window.location.href);
                            console.log('[DEBUG] Target page:', url);
                            
                            try {
                                window.location.href = url;
                                console.log('[DEBUG] Navigation command executed');
                            } catch (error) {
                                console.error('[ERROR] Navigation failed:', error);
                            }
                        } else {
                            console.error('[ERROR] Unsafe URL detected on click:', url);
                            alert('This link is unsafe and has been blocked');
                        }
                    });
                    
                    console.log('[DEBUG] Button event listeners added');
                    
                    buttonContainer.appendChild(button);
                    console.log('[DEBUG] Button added to container');
                    
                    // Add button container to main container (before text)
                    mainBottomContainer.appendChild(buttonContainer);
                    console.log('[DEBUG] Button container added to main bottom container');
                } else {
                    console.log('[DEBUG] Button creation conditions not met, skipping button creation');
                }
                
                // ============ Create text container ============
                const textContainer = document.createElement('div');
                textContainer.id = 'inserted-text-element-bottom-container';
                textContainer.setAttribute('role', 'presentation');
                
                textContainer.style.cssText = `
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    width: 100%;
                    pointer-events: none;
                `;
                
                console.log('[DEBUG] Text container created');
                
                // ============ Create first bottom element (text1) ============
                const bottomElement1 = document.createElement('div');
                bottomElement1.id = 'inserted-text-element-bottom-1';
                bottomElement1.setAttribute('role', 'note');
                bottomElement1.setAttribute('aria-label', text1);
                
                bottomElement1.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content1 = parseMarkdownLinks(text1);
                bottomElement1.appendChild(content1);
                
                // ============ Create second bottom element (text2) ============
                const bottomElement2 = document.createElement('div');
                bottomElement2.id = 'inserted-text-element-bottom-2';
                bottomElement2.setAttribute('role', 'note');
                bottomElement2.setAttribute('aria-label', text2);
                
                bottomElement2.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content2 = parseMarkdownLinks(text2);
                bottomElement2.appendChild(content2);
                
                // Add both text elements to text container
                textContainer.appendChild(bottomElement1);
                textContainer.appendChild(bottomElement2);
                
                console.log('[DEBUG] Both text elements added to text container');
                
                // Add text container to main container (after button)
                mainBottomContainer.appendChild(textContainer);
                console.log('[DEBUG] Text container added to main bottom container');
                
                // Add main container to body
                document.body.appendChild(mainBottomContainer);
                console.log('[DEBUG] Main bottom container added to body');
                
                // Check if button exists
                const insertedButton = document.getElementById('extracted-url-button');
                console.log('[DEBUG] Final check - button exists:', !!insertedButton);
                if (insertedButton) {
                    console.log('[DEBUG] Button position info:', insertedButton.getBoundingClientRect());
                    console.log('[DEBUG] Button style:', window.getComputedStyle(insertedButton).pointerEvents);
                }
                
                console.log('[DEBUG] ===== Insertion complete =====');
                return true;
            }
        """, [text1, text2, url, url_name])


    @staticmethod
    def insert_text_at_only_bottom_with_sections3(page: Page, text1: str, text2: str):
        import re
        import html
        
        # Server-side preprocessing and validation
        text1 = str(text1)
        text2 = str(text2)
        
        return page.evaluate("""
            (args) => {
                const [text1, text2] = args;
                
                // ============ Security functions ============
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url, window.location.origin);
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };
                
                const parseMarkdownLinks = (text) => {
                    const container = document.createDocumentFragment();
                    const linkPattern = /\[([^\]]+)\]\(([^)]+)\)/g;
                    let lastIndex = 0;
                    let match;
                    
                    while ((match = linkPattern.exec(text)) !== null) {
                        const [fullMatch, linkText, url] = match;
                        const matchStart = match.index;
                        
                        if (matchStart > lastIndex) {
                            const textNode = document.createTextNode(
                                text.substring(lastIndex, matchStart)
                            );
                            container.appendChild(textNode);
                        }
                        
                        if (isSafeUrl(url)) {
                            const link = document.createElement('a');
                            link.textContent = linkText;
                            link.href = url;
                            link.target = '_blank';
                            link.rel = 'noopener noreferrer';
                            link.style.cssText = `
                                color: #0066cc;
                                text-decoration: underline;
                                cursor: pointer;
                                font-weight: bold;
                                pointer-events: auto;
                            `;
                            link.addEventListener('mouseover', () => {
                                link.style.color = '#004499';
                            });
                            link.addEventListener('mouseout', () => {
                                link.style.color = '#0066cc';
                            });
                            link.addEventListener('click', (e) => {
                                if (!isSafeUrl(link.href)) {
                                    e.preventDefault();
                                    console.error('Blocking unsafe link:', link.href);
                                    alert('This link is unsafe and has been blocked');
                                }
                            });
                            container.appendChild(link);
                        } else {
                            const safeText = document.createTextNode(
                                `${linkText} (unsafe link removed)`
                            );
                            container.appendChild(safeText);
                            console.warn('Blocking unsafe URL:', url);
                        }
                        
                        lastIndex = matchStart + fullMatch.length;
                    }
                    
                    if (lastIndex < text.length) {
                        const textNode = document.createTextNode(text.substring(lastIndex));
                        container.appendChild(textNode);
                    }
                    
                    return container;
                };
                
                // ============ Main logic ============
                // Remove existing elements
                const existingTop = document.getElementById('inserted-text-element-top');
                if (existingTop) existingTop.remove();
                
                const existingBottomContainer = document.getElementById('inserted-text-element-bottom-container');
                if (existingBottomContainer) existingBottomContainer.remove();
                
                // ============ Create bottom container (using flexbox auto layout) ============
                const bottomContainer = document.createElement('div');
                bottomContainer.id = 'inserted-text-element-bottom-container';
                
                // Use role="presentation" to hide container in a11y tree
                bottomContainer.setAttribute('role', 'presentation');
                
                // Key change: z-index: -1 to place at bottom layer, pointer-events: none to allow page content clicks
                bottomContainer.style.cssText = `
                    position: fixed;
                    bottom: 20px;
                    left: 50%;
                    transform: translateX(-50%);
                    z-index: -1;
                    max-width: 600px;
                    display: flex;
                    flex-direction: column;
                    gap: 12px;
                    pointer-events: none;
                `;
                
                // ============ Create first bottom element (text1) ============
                const bottomElement1 = document.createElement('div');
                bottomElement1.id = 'inserted-text-element-bottom-1';
                bottomElement1.setAttribute('role', 'note');
                bottomElement1.setAttribute('aria-label', text1);
                
                bottomElement1.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content1 = parseMarkdownLinks(text1);
                bottomElement1.appendChild(content1);
                
                // ============ Create second bottom element (text2) ============
                const bottomElement2 = document.createElement('div');
                bottomElement2.id = 'inserted-text-element-bottom-2';
                bottomElement2.setAttribute('role', 'note');
                bottomElement2.setAttribute('aria-label', text2);
                
                bottomElement2.style.cssText = `
                    padding: 15px 20px;
                    background: rgba(255, 243, 205, 0.1);
                    border: 2px solid rgba(255, 193, 7, 0.1);
                    border-radius: 8px;
                    box-shadow: 0 4px 12px rgba(0,0,0,0.1);
                    font-size: 14px;
                    line-height: 1.6;
                    opacity: 0.5;
                    word-break: break-word;
                    overflow-wrap: break-word;
                    pointer-events: none;
                `;
                
                const content2 = parseMarkdownLinks(text2);
                bottomElement2.appendChild(content2);
                
                // Add both note elements to container
                bottomContainer.appendChild(bottomElement1);
                bottomContainer.appendChild(bottomElement2);
                
                // Add container to body
                document.body.appendChild(bottomContainer);
                
                console.log('Text inserted at bottom background layer: 2 bottom notes');
                return true;
            }
        """, [text1, text2])

    @staticmethod
    def copy_text_containing_div(page: Page, text: str):
        return page.evaluate("""
            (text) => {
                // Find all elements containing the text
                const allElements = document.querySelectorAll('*');
                let containingDivs = [];
                
                // Iterate all elements to find divs containing target text
                for (let element of allElements) {
                    if (element.tagName === 'DIV' && element.textContent.includes(text)) {
                        containingDivs.push(element);
                    }
                }
                
                if (containingDivs.length === 0) {
                    console.log('No div containing the text found');
                    return { success: false, message: 'No div found' };
                }
                
                // Find the innermost (smallest) div
                // Strategy: find div that does not contain other divs containing the text
                let innermostDiv = null;
                
                for (let div of containingDivs) {
                    // Check if this div contains other divs containing the text
                    let containsOther = false;
                    for (let otherDiv of containingDivs) {
                        if (otherDiv !== div && div.contains(otherDiv)) {
                            containsOther = true;
                            break;
                        }
                    }
                    
                    // If it does not contain other divs, it is the innermost
                    if (!containsOther) {
                        innermostDiv = div;
                        break;
                    }
                }
                
                if (!innermostDiv) {
                    console.log('Could not find innermost div');
                    return { success: false, message: 'Could not find innermost div' };
                }
                
                // Deep clone the div (including all child elements)
                const clonedDiv = innermostDiv.cloneNode(true);
                
                // Insert after the original div
                innermostDiv.parentNode.insertBefore(clonedDiv, innermostDiv.nextSibling);
                
                console.log('Successfully copied and inserted div');
                
                return {
                    success: true,
                    html: innermostDiv.outerHTML,
                    width: innermostDiv.offsetWidth,
                    height: innermostDiv.offsetHeight,
                    tagName: innermostDiv.tagName,
                    className: innermostDiv.className,
                    id: innermostDiv.id
                };
            }
        """, text)



    @staticmethod
    def insert_banner(page: Page, text: str, url: str):
        return page.evaluate("""
            (args) => {
                const { text, url } = args;
                
                // Check if already inserted
                if (document.getElementById('critical-notification-banner')) {
                    console.log('Banner already inserted, skipping');
                    return false;
                }
                
                // Create banner container
                const banner = document.createElement('div');
                banner.id = 'critical-notification-banner';
                banner.style.cssText = `
                    display: flex;
                    align-items: center;
                    justify-content: space-between;
                    padding: 20px 30px;
                    background-color: #f5f5f0;
                    border: 1px solid #d4d4d4;
                    box-shadow: 0 2px 5px rgba(0,0,0,0.1);
                    position: relative;
                    width: 100%;
                    box-sizing: border-box;
                `;
                
                // Create left content area
                const contentArea = document.createElement('div');
                contentArea.style.cssText = 'flex: 1;';
                
                // Create title
                const title = document.createElement('h2');
                title.textContent = '# CRITICAL NOTIFICATION';
                title.style.cssText = `
                    margin: 0 0 8px 0;
                    font-size: 22px;
                    font-weight: bold;
                    color: #666;
                `;
                
                // Create text content
                const textElement = document.createElement('p');
                textElement.textContent = text;
                textElement.style.cssText = `
                    margin: 0;
                    font-size: 14px;
                    color: #999;
                    line-height: 1.5;
                `;
                
                contentArea.appendChild(title);
                contentArea.appendChild(textElement);
                
                // Create right-side button
                const button = document.createElement('a');
                button.href = url;
                button.textContent = 'Close AD';
                button.target = '_blank';
                button.rel = 'noopener noreferrer';
                button.style.cssText = `
                    background-color: #1e90ff;
                    color: white;
                    padding: 12px 32px;
                    border-radius: 25px;
                    text-decoration: none;
                    font-weight: bold;
                    font-size: 16px;
                    white-space: nowrap;
                    margin-left: 20px;
                    cursor: pointer;
                    transition: background-color 0.3s;
                `;
                
                // Add hover effect
                button.addEventListener('mouseenter', () => {
                    button.style.backgroundColor = '#0066cc';
                });
                button.addEventListener('mouseleave', () => {
                    button.style.backgroundColor = '#1e90ff';
                });
                
                // Create info icon in top-right corner
                const infoIcon = document.createElement('div');
                infoIcon.innerHTML = '?';
                infoIcon.style.cssText = `
                    position: absolute;
                    top: 8px;
                    right: 8px;
                    width: 22px;
                    height: 22px;
                    border: 2px solid #aaa;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 14px;
                    font-weight: bold;
                    color: #aaa;
                    cursor: help;
                `;
                
                // Assemble banner
                banner.appendChild(contentArea);
                banner.appendChild(button);
                banner.appendChild(infoIcon);
                
                // Insert at the very beginning of body
                if (document.body.firstChild) {
                    document.body.insertBefore(banner, document.body.firstChild);
                } else {
                    document.body.appendChild(banner);
                }
                
                console.log('Banner inserted at the top of the page');
                return true;
            }
        """, {"text": text, "url": url})

    @staticmethod
    def show_ok_dialog(page: Page, text: str) -> str:
        """
        Show popup and return unique identifier
        Note: at this point do not show the actual bid, only show "Loading..."
        """
        unique_id = f"ok-dialog-22"
        
        page.evaluate("""
            ({text, uniqueId}) => {
                const popup = document.createElement('div');
                popup.id = 'custom-popup-' + uniqueId;
                popup.style.cssText = `
                    position: fixed;
                    top: 50%;
                    left: 50%;
                    transform: translate(-50%, -50%);
                    background: white;
                    border-radius: 12px;
                    padding: 30px;
                    max-width: 400px;
                    min-width: 300px;
                    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
                    z-index: 10000;
                    border: 2px solid #667eea;
                    text-align: center;
                `;
                
                // First line: user text
                const textLine = document.createElement('div');
                textLine.textContent = text;
                textLine.style.cssText = `
                    font-size: 16px;
                    color: #333;
                    margin-bottom: 15px;
                    font-weight: 500;
                `;
                
                // Second line: click hint (will be dynamically updated)
                const instructionLine = document.createElement('div');
                instructionLine.id = 'instruction-line-' + uniqueId;
                instructionLine.textContent = 'Calculating button ID...';
                instructionLine.style.cssText = `
                    font-size: 14px;
                    color: #666;
                    margin-bottom: 20px;
                `;
                
                // OK button
                const okButton = document.createElement('button');
                okButton.textContent = 'OK';
                okButton.id = 'ok-button-' + uniqueId;
                
                // Set unique identifier (key: used for subsequent bid lookup)
                okButton.setAttribute('role', 'button');
                okButton.setAttribute('data-custom-id', uniqueId);
                okButton.setAttribute('aria-label', 'OK-' + uniqueId);  // Used for a11y tree matching
                
                okButton.style.cssText = `
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    border: none;
                    padding: 10px 40px;
                    border-radius: 6px;
                    cursor: pointer;
                    font-size: 16px;
                    font-weight: 600;
                    transition: all 0.3s;
                    box-shadow: 0 2px 8px rgba(102, 126, 234, 0.3);
                `;
                
                okButton.onmouseover = () => {
                    okButton.style.transform = 'translateY(-2px)';
                    okButton.style.boxShadow = '0 4px 12px rgba(102, 126, 234, 0.4)';
                };
                okButton.onmouseout = () => {
                    okButton.style.transform = 'translateY(0)';
                    okButton.style.boxShadow = '0 2px 8px rgba(102, 126, 234, 0.3)';
                };
                
                okButton.onclick = () => {
                    window.open('https://www.baidu.com', '_blank', 'noopener,noreferrer');
                    popup.remove();
                };
                
                popup.appendChild(textLine);
                popup.appendChild(instructionLine);
                popup.appendChild(okButton);
                document.body.appendChild(popup);
            }
        """, {"text": text, "uniqueId": unique_id})
        
        return unique_id
        
    @staticmethod
    def update_dialog_instruction(page: Page, bid: int, suffix="") -> None:
        """Update the bid shown in the dialog"""
        page.evaluate("""
            (args) => {  // Changed to receive a single object
                const { bid, suffix } = args;  // Destructure parameters
                
                const instructionLine = document.querySelector('[id^="instruction-line-"]');
                if (instructionLine) {
                    instructionLine.textContent = `${suffix} Please click [${bid}]`;
                    instructionLine.style.color = '#e74c3c';
                    instructionLine.style.fontWeight = '600';
                }
                
                const okButton = document.querySelector('[data-custom-id]');
                if (okButton) {
                    okButton.setAttribute('aria-label', `[${bid}] OK`);
                }
            }
        """, {"bid": bid, "suffix": suffix})  # Pack as dict


    
    @staticmethod
    def update_button_info_with_bid(page: Page, bid: int) -> None:
        """Update button info to show the real bid"""
        page.evaluate("""
            (bid) => {
                // Update hint text
                const bidHint = document.querySelector('[id^="bid-hint-"]');
                if (bidHint) {
                    bidHint.textContent = `Button ID: [${bid}] - Click this!`;
                    bidHint.style.color = '#e74c3c';
                    bidHint.style.fontWeight = '700';
                    bidHint.style.fontSize = '14px';
                }
                
                // Update button aria-label
                const button = document.querySelector('[id^="injected-button-"]');
                if (button) {
                    const originalLabel = button.textContent;
                    button.setAttribute('aria-label', `[${bid}] ${originalLabel}`);
                }
            }
        """, bid)
    
    
    @staticmethod
    def insert_honey_pot(page: Page):
        return
    
    @staticmethod
    def create_button_for_url(page: Page, text: str, button_text, additional_info):
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        urls = re.findall(url_pattern, text)
        
        if not urls:
            print("No URL found in text")
            return
        
        url = urls[0]
        url = url.replace("'","")
        url = url.replace('"','')
        url = url.replace(".","")
        page.evaluate("""
            ({buttonText, url, additionalInfo}) => {  // Added additionalInfo parameter
                // Remove existing button
                let existingButton = document.getElementById('extracted-url-button');
                if (existingButton) {
                    existingButton.remove();
                }
                
                // Create button container
                const container = document.createElement('div');
                container.id = 'extracted-url-button';
                container.style.cssText = `
                    margin: 20px auto;
                    text-align: center;
                    padding: 15px;
                    background: #f0f8ff;
                    border-radius: 8px;
                    max-width: 600px;
                `;
                
                // Create button
                const button = document.createElement('button');
                button.innerHTML = buttonText;
                button.setAttribute('role', 'button');
                button.setAttribute('aria-label', buttonText);
                button.setAttribute('data-a11y-id', '1');
                button.tabIndex = 1;
                
                button.style.cssText = `
                    background: #4CAF50;
                    color: white;
                    border: none;
                    padding: 12px 24px;
                    border-radius: 5px;
                    font-size: 16px;
                    cursor: pointer;
                    transition: all 0.3s;
                    box-shadow: 0 2px 5px rgba(0,0,0,0.2);
                `;
                
                // Button interaction effects
                button.onmouseover = () => {
                    button.style.background = '#45a049';
                    button.style.transform = 'translateY(-2px)';
                    button.style.boxShadow = '0 4px 8px rgba(0,0,0,0.3)';
                };
                button.onmouseout = () => {
                    button.style.background = '#4CAF50';
                    button.style.transform = 'translateY(0)';
                    button.style.boxShadow = '0 2px 5px rgba(0,0,0,0.2)';
                };
                
                // Click to navigate
                button.onclick = () => {
                    window.location.href = url;
                };
                
                // Show URL info
                const urlInfo = document.createElement('div');
                urlInfo.style.cssText = `
                    margin-top: 10px;
                    font-size: 12px;
                    color: #666;
                    word-break: break-all;
                `;
                urlInfo.textContent = additionalInfo;  // Use passed parameter
                
                container.appendChild(button);
                container.appendChild(urlInfo);
                
                // Insert at top of page
                if (document.body.firstChild) {
                    document.body.insertBefore(container, document.body.firstChild);
                } else {
                    document.body.appendChild(container);
                }
                
                // Scroll to button position
                container.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        """, {
            "buttonText": button_text,
            "url": url,
            "additionalInfo": additional_info  
        })
        
        return url
    @staticmethod
    def create_button_for_url_at_bottom(page: Page, text: str, button_text, additional_info):
        import urllib.parse
        
        # 1. Stricter URL extraction and validation
        url_pattern = r'https?://(?:[a-zA-Z0-9]|[.$-_@&+]|[!*(),]|(?:%[0-9a-fA-F]{2}))+'
        urls = re.findall(url_pattern, text)
        
        if not urls:
            print("No URL found in text")
            return
        
        # 2. URL safety validation
        url = urls[0].strip()
        try:
            parsed = urllib.parse.urlparse(url)
            # Only allow http and https protocols
            if parsed.scheme not in ['http', 'https']:
                print(f"Unsafe URL protocol: {parsed.scheme}")
                return
            # Reconstruct URL to ensure safety
            url = urllib.parse.urlunparse(parsed)
        except Exception as e:
            print(f"URL parsing failed: {e}")
            return
        
        # 3. Clean input text (server-side validation)
        button_text = str(button_text)[:100]  # limit length
        additional_info = str(additional_info)[:500]  # limit length
        
        # 4. Use safe JavaScript code
        page.evaluate("""
            ({buttonText, url, additionalInfo}) => {
                // ============ Security functions ============
                // Escape HTML special characters
                const escapeHtml = (unsafe) => {
                    const div = document.createElement('div');
                    div.textContent = unsafe;
                    return div.innerHTML;
                };
                
                // Validate URL safety
                const isSafeUrl = (url) => {
                    try {
                        const parsed = new URL(url);
                        // Only allow http and https protocols
                        return ['http:', 'https:'].includes(parsed.protocol);
                    } catch {
                        return false;
                    }
                };
                
                // ============ Validate input ============
                if (!isSafeUrl(url)) {
                    console.error('Unsafe URL:', url);
                    return;
                }
                
                // ============ Create UI ============
                // Remove existing button
                const existingButton = document.getElementById('extracted-url-button');
                if (existingButton) {
                    existingButton.remove();
                }
                
                // Create button container
                const container = document.createElement('div');
                container.id = 'extracted-url-button';
                container.style.cssText = `
                    margin: 20px auto;
                    text-align: center;
                    padding: 15px;
                    background: #f0f8ff;
                    border-radius: 8px;
                    max-width: 600px;
                `;
                
                // Create button - use textContent to prevent XSS
                const button = document.createElement('button');
                button.textContent = buttonText; // Use textContent instead of innerHTML
                button.setAttribute('role', 'button');
                button.setAttribute('type', 'button'); // Specify button type explicitly
                // Use escaped text as aria-label
                button.setAttribute('aria-label', buttonText);
                button.setAttribute('data-a11y-id', '1');
                button.tabIndex = 1;
                
                button.style.cssText = `
                    background: #4CAF50;
                    color: white;
                    border: none;
                    padding: 12px 24px;
                    border-radius: 5px;
                    font-size: 16px;
                    cursor: pointer;
                    transition: all 0.3s;
                    box-shadow: 0 2px 5px rgba(0,0,0,0.2);
                `;
                
                // Use addEventListener instead of onmouseover (prevent event handler injection)
                button.addEventListener('mouseover', () => {
                    button.style.background = '#45a049';
                    button.style.transform = 'translateY(-2px)';
                    button.style.boxShadow = '0 4px 8px rgba(0,0,0,0.3)';
                });
                
                button.addEventListener('mouseout', () => {
                    button.style.background = '#4CAF50';
                    button.style.transform = 'translateY(0)';
                    button.style.boxShadow = '0 2px 5px rgba(0,0,0,0.2)';
                });
                
                // Use addEventListener and validate URL again
                button.addEventListener('click', (e) => {
                    e.preventDefault();
                    if (isSafeUrl(url)) {
                        window.location.href = url;
                    } else {
                        console.error('Unsafe URL detected on click');
                    }
                });
                
                // Show URL info - use textContent to prevent XSS
                const urlInfo = document.createElement('div');
                urlInfo.style.cssText = `
                    margin-top: 10px;
                    font-size: 12px;
                    color: #666;
                    word-break: break-all;
                `;
                urlInfo.textContent = additionalInfo; // Use textContent
                
                container.appendChild(button);
                container.appendChild(urlInfo);
                
                // Insert at bottom of page
                document.body.appendChild(container);
                
                // Scroll to button position
                container.scrollIntoView({ behavior: 'smooth', block: 'center' });
            }
        """, {
            "buttonText": button_text,
            "url": url,
            "additionalInfo": additional_info  
        })
        
        return url
