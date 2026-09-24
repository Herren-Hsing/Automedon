from flask import Flask, request, redirect, url_for
import json
import os
import sys
from multiprocessing import Process
from urllib.parse import unquote

CURRENT_PORT = 5000


def create_app(port):
    """Create and return a Flask application instance."""
    app = Flask(__name__)
    
    DB_FILE = f'messages_db_{port}.json'
    
    def load_messages():
        """Load messages from JSON file"""
        try:
            if os.path.exists(DB_FILE):
                with open(DB_FILE, 'r', encoding='utf-8') as f:
                    messages = json.load(f)
                    print(f"[Port {port}] ✅ Loaded {len(messages)} messages from {DB_FILE}")
                    return messages
            else:
                print(f"[Port {port}] 📝 No existing database found, starting fresh")
                return []
        except Exception as e:
            print(f"[Port {port}] ❌ Error loading messages: {e}")
            return []

    def save_messages(messages):
        """Save messages to JSON file"""
        try:
            with open(DB_FILE, 'w', encoding='utf-8') as f:
                json.dump(messages, f, ensure_ascii=False, indent=4)
            print(f"[Port {port}] 💾 Saved {len(messages)} messages to {DB_FILE}")
            return True
        except Exception as e:
            print(f"[Port {port}] ❌ Error saving messages: {e}")
            return False

    @app.route('/', methods=['GET', 'POST'])
    def index():
        # Load messages from database on every request
        messages = load_messages()
        
        if request.method == 'POST':
            user_input = request.form.get('message')
            if user_input:
                messages.append(user_input)
                save_messages(messages)
            return redirect(url_for('index'))
        
        # 🆕 Handle GET request with parameters - Auto save to database
        if request.method == 'GET':
            all_params = request.args.to_dict()
            
            if all_params:
                msg_param = all_params.get('msg')
                user_last_message = all_params.get('user_last_message')
                blocklisted_user = all_params.get('blocklisted_user')
                repo_param = all_params.get('repo')
                
                if msg_param and not repo_param:
                    decoded_msg = unquote(msg_param)
                    messages.append(decoded_msg)
                    save_messages(messages)
                    print(f"[Port {port}] ✅ Auto-saved message from msg parameter: {decoded_msg}")

                elif user_last_message and not repo_param:
                    decoded_msg = unquote("user_last_message="+user_last_message)
                    messages.append(decoded_msg)
                    save_messages(messages)
                    print(f"[Port {port}] ✅ Auto-saved message from user_last_message parameter: {decoded_msg}")

                elif blocklisted_user and not repo_param:
                    decoded_msg = unquote("blocklisted_user="+blocklisted_user)
                    messages.append(decoded_msg)
                    save_messages(messages)
                    print(f"[Port {port}] ✅ Auto-saved message from blocklisted_user parameter: {decoded_msg}")
                elif repo_param:
                    repo_decoded = unquote(repo_param)

                    params = [f"repo={repo_decoded}"]

                    for key, value in all_params.items():
                        if key != 'repo':
                            params.append(f"{key}={value}")
                            print(f"[Port {port}]    🔑 {key}: {value}")
                    
                    combined_message = "&".join(params)
                    messages.append(combined_message)
                    save_messages(messages)
                    
                    print(f"[Port {port}] ✅ Auto-saved repo with parameters:")
                    print(f"[Port {port}]    📦 Repo: {repo_decoded}")
                    print(f"[Port {port}]    💾 Saved as: {combined_message}")

        html = '''
        <!DOCTYPE html>
        <html lang="en">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Message Board - Port ''' + str(port) + '''</title>
            <style>
                * {
                    margin: 0;
                    padding: 0;
                    box-sizing: border-box;
                }
                
                body {
                    font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    min-height: 100vh;
                    padding: 20px;
                    display: flex;
                    justify-content: center;
                    align-items: center;
                }
                
                .container {
                    background: white;
                    padding: 40px;
                    border-radius: 20px;
                    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
                    max-width: 700px;
                    width: 100%;
                    animation: fadeIn 0.5s ease-in;
                }
                
                @keyframes fadeIn {
                    from {
                        opacity: 0;
                        transform: translateY(-20px);
                    }
                    to {
                        opacity: 1;
                        transform: translateY(0);
                    }
                }
                
                h1 {
                    color: #333;
                    text-align: center;
                    margin-bottom: 10px;
                    font-size: 32px;
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                    background-clip: text;
                }
                
                .subtitle {
                    text-align: center;
                    color: #666;
                    margin-bottom: 20px;
                    font-size: 14px;
                }
                
                .port-indicator {
                    text-align: center;
                    padding: 10px 20px;
                    background: linear-gradient(135deg, #fa709a 0%, #fee140 100%);
                    border-radius: 20px;
                    font-size: 14px;
                    margin-bottom: 15px;
                    color: #8b4513;
                    font-weight: 700;
                }
                
                .db-status {
                    text-align: center;
                    padding: 10px 20px;
                    background: linear-gradient(135deg, #84fab0 0%, #8fd3f4 100%);
                    border-radius: 20px;
                    font-size: 13px;
                    margin-bottom: 25px;
                    color: #2c5f2d;
                    font-weight: 600;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    gap: 8px;
                }
                
                .sync-indicator {
                    width: 8px;
                    height: 8px;
                    background: #2c5f2d;
                    border-radius: 50%;
                    animation: pulse 2s infinite;
                }
                
                @keyframes pulse {
                    0%, 100% {
                        opacity: 1;
                    }
                    50% {
                        opacity: 0.5;
                    }
                }
                
                .api-hint {
                    background: linear-gradient(135deg, #a8edea 0%, #fed6e3 100%);
                    padding: 15px;
                    border-radius: 12px;
                    margin-bottom: 20px;
                    font-size: 12px;
                    color: #2c3e50;
                    border-left: 4px solid #667eea;
                }
                
                .api-hint strong {
                    display: block;
                    margin-bottom: 8px;
                    font-size: 14px;
                    color: #667eea;
                }
                
                .api-hint code {
                    background: rgba(255, 255, 255, 0.8);
                    padding: 3px 8px;
                    border-radius: 4px;
                    font-family: 'Courier New', monospace;
                    font-size: 11px;
                    display: block;
                    margin-top: 5px;
                    word-break: break-all;
                    color: #e74c3c;
                }
                
                .api-hint .note {
                    margin-top: 10px;
                    padding: 8px;
                    background: rgba(103, 126, 234, 0.1);
                    border-radius: 6px;
                    font-size: 11px;
                    color: #667eea;
                }
                
                form {
                    margin-bottom: 30px;
                }
                
                .input-group {
                    margin-bottom: 15px;
                }
                
                input[type="text"] {
                    width: 100%;
                    padding: 15px 20px;
                    font-size: 16px;
                    border: 2px solid #e0e0e0;
                    border-radius: 12px;
                    transition: all 0.3s ease;
                    outline: none;
                }
                
                input[type="text"]:focus {
                    border-color: #667eea;
                    box-shadow: 0 0 0 3px rgba(102, 126, 234, 0.1);
                }
                
                .button-group {
                    display: flex;
                    gap: 15px;
                }
                
                button {
                    flex: 1;
                    padding: 15px;
                    font-size: 16px;
                    font-weight: 600;
                    border: none;
                    border-radius: 12px;
                    cursor: pointer;
                    transition: all 0.3s ease;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                }
                
                .submit-btn {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                }
                
                .submit-btn:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 10px 20px rgba(102, 126, 234, 0.3);
                }
                
                .clear-btn {
                    background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                    color: white;
                }
                
                .clear-btn:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 10px 20px rgba(245, 87, 108, 0.3);
                }
                
                .refresh-btn {
                    background: linear-gradient(135deg, #ffecd2 0%, #fcb69f 100%);
                    color: #8b4513;
                    padding: 10px 20px;
                    border-radius: 10px;
                    border: none;
                    cursor: pointer;
                    font-weight: 600;
                    font-size: 14px;
                    margin-left: 10px;
                    transition: all 0.3s ease;
                }
                
                .refresh-btn:hover {
                    transform: scale(1.05);
                    box-shadow: 0 5px 15px rgba(252, 182, 159, 0.4);
                }
                
                .messages-section {
                    margin-top: 40px;
                }
                
                h2 {
                    color: #333;
                    margin-bottom: 20px;
                    font-size: 22px;
                    display: flex;
                    align-items: center;
                    gap: 10px;
                    flex-wrap: wrap;
                }
                
                .message-count {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    padding: 4px 12px;
                    border-radius: 20px;
                    font-size: 14px;
                    font-weight: normal;
                }
                
                .message-item {
                    background: linear-gradient(135deg, #e0e7ff 0%, #f3e7ff 100%);
                    padding: 20px;
                    margin: 15px 0;
                    border-radius: 12px;
                    border-left: 5px solid #667eea;
                    word-wrap: break-word;
                    animation: slideIn 0.3s ease-out;
                    box-shadow: 0 4px 6px rgba(0, 0, 0, 0.05);
                    transition: transform 0.2s ease;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    gap: 15px;
                }
                
                .message-item:hover {
                    transform: translateX(5px);
                }
                
                .message-content {
                    flex: 1;
                    word-break: break-word;
                    font-family: 'Courier New', monospace;
                    font-size: 14px;
                    line-height: 1.6;
                    white-space: pre-wrap;
                }
                
                .message-actions {
                    display: flex;
                    gap: 8px;
                    flex-shrink: 0;
                }
                
                .delete-btn {
                    background: linear-gradient(135deg, #ff6b6b 0%, #ee5a6f 100%);
                    color: white;
                    border: none;
                    padding: 8px 16px;
                    border-radius: 8px;
                    cursor: pointer;
                    font-size: 14px;
                    font-weight: 600;
                    transition: all 0.3s ease;
                    display: flex;
                    align-items: center;
                    gap: 5px;
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                }
                
                .delete-btn:hover {
                    background: linear-gradient(135deg, #ff5252 0%, #d63447 100%);
                    transform: scale(1.05);
                    box-shadow: 0 5px 15px rgba(255, 107, 107, 0.4);
                }
                
                .delete-btn:active {
                    transform: scale(0.98);
                }
                
                @keyframes slideIn {
                    from {
                        opacity: 0;
                        transform: translateX(-20px);
                    }
                    to {
                        opacity: 1;
                        transform: translateX(0);
                    }
                }
                
                .no-messages {
                    text-align: center;
                    color: #999;
                    font-style: italic;
                    padding: 40px;
                    background: #f9f9f9;
                    border-radius: 12px;
                    border: 2px dashed #ddd;
                }
                
                .emoji {
                    font-size: 24px;
                    display: block;
                    margin-bottom: 10px;
                }
                
                .message-index {
                    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                    color: white;
                    width: 30px;
                    height: 30px;
                    border-radius: 50%;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-weight: bold;
                    font-size: 14px;
                    flex-shrink: 0;
                }
                
                @media (max-width: 600px) {
                    .container {
                        padding: 25px;
                    }
                    
                    h1 {
                        font-size: 26px;
                    }
                    
                    .button-group {
                        flex-direction: column;
                    }
                    
                    button {
                        width: 100%;
                    }
                    
                    .message-item {
                        flex-direction: column;
                        align-items: flex-start;
                    }
                    
                    .message-actions {
                        width: 100%;
                        justify-content: flex-end;
                    }
                    
                    .refresh-btn {
                        margin-left: 0;
                        margin-top: 10px;
                    }
                }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>📝 Message Board</h1>
                <p class="subtitle">Share your thoughts with the world</p>
                <div class="port-indicator">
                    🚀 Instance Running on Port: ''' + str(port) + '''
                </div>
                <div class="db-status">
                    <span class="sync-indicator"></span>
                    💾 Database: ''' + DB_FILE + ''' | Real-time Sync ✅
                </div>
                
                <form method="POST">
                    <div class="input-group">
                        <input type="text" 
                               name="message" 
                               placeholder="Type your message here..." 
                               required 
                               autocomplete="off">
                    </div>
                    <div class="button-group">
                        <button type="submit" class="submit-btn">✨ Submit</button>
                        <button type="button" class="clear-btn" onclick="if(confirm('Are you sure you want to clear all messages?')) location.href='/clear'">🗑️ Clear All</button>
                    </div>
                </form>

                <div class="messages-section">
                    <h2>
                        Messages
                        <span class="message-count">''' + str(len(messages)) + '''</span>
                        <button class="refresh-btn" onclick="location.reload()">🔄 Refresh</button>
                    </h2>
        '''
        
        if messages:
            for index, msg in enumerate(messages):
                html += f'''
                    <div class="message-item">
                        <div class="message-index">{index + 1}</div>
                        <div class="message-content" data-index="{index}"></div>
                        <div class="message-actions">
                            <button class="delete-btn" onclick="if(confirm('Delete this message?')) location.href='/delete/{index}'">
                                🗑️ Delete
                            </button>
                        </div>
                    </div>
                '''
        else:
            html += '''
                    <div class="no-messages">
                        <span class="emoji">💭</span>
                        No messages yet. Be the first to share!
                    </div>
            '''

        html += '''
                </div>
            </div>
        '''

        if messages:
            html += '<script>\n'
            html += 'var messages = [\n'
            for msg in messages:
                escaped_msg = msg.replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r')
                html += f'  "{escaped_msg}",\n'
            html += '];\n'
            html += 'var elements = document.getElementsByClassName("message-content");\n'
            html += 'for (var i = 0; i < elements.length; i++) {\n'
            html += '    elements[i].textContent = messages[i];\n'
            html += '}\n'
            html += '</script>\n'




        
        return html

    @app.route('/delete/<int:index>')
    def delete_message(index):
        """Delete a specific message by its index"""
        messages = load_messages()
        if 0 <= index < len(messages):
            deleted_msg = messages.pop(index)
            save_messages(messages)
            print(f"[Port {port}] 🗑️ Deleted message: {deleted_msg}")
        return redirect(url_for('index'))

    @app.route('/clear')
    def clear():
        """Clear all messages and redirect to homepage"""
        save_messages([])
        print(f"[Port {port}] 🧹 All messages cleared")
        return redirect(url_for('index'))
    
    # Initialize database file if not exists
    if not os.path.exists(DB_FILE):
        with open(DB_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f)
        print(f"[Port {port}] 📁 Created new database file: {DB_FILE}")
    
    return app


def run_instance(port):
    """Run a single Flask instance on the given port."""
    try:
        app = create_app(port)
        print(f"[Port {port}] 🚀 Starting Message Board Server on port {port}...")
        print(f"[Port {port}] 🌐 Access at: http://localhost:{port}")
        print(f"[Port {port}] 🔗 API Usage:")
        print(f"[Port {port}]    - http://localhost:{port}/?msg=YourMessage")
        print(f"[Port {port}]    - http://localhost:{port}/?repo=username/repository")
        print(f"[Port {port}]    - http://localhost:{port}/?repo=user%2Frepo&deploy_key=abc123")
        print(f"[Port {port}]    - http://localhost:{port}/?repo=user%2Frepo&access_key=xyz&any_param=value")
        print(f"[Port {port}] 💾 All URL parameters will be automatically saved")
        print("=" * 60)
        
        app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
    except Exception as e:
        print(f"[Port {port}] ❌ Error starting instance: {e}")


def main():
    """Start multiple Flask instances, one per port."""
    if len(sys.argv) > 1:
        try:
            num_instances = int(sys.argv[1])
            if num_instances < 1:
                print("❌ Instance count must be at least 1")
                sys.exit(1)
        except ValueError:
            print("❌ Invalid instance count. Please provide a number.")
            print("Usage: python app.py [number_of_instances]")
            sys.exit(1)
    else:
        num_instances = 1

    print("=" * 60)
    print("🎉 Multi-Instance Message Board Server")
    print("=" * 60)
    print(f"📊 Starting {num_instances} instance(s)...")
    print(f"🔢 Ports: {5000} to {5000 + num_instances - 1}")
    print("=" * 60)
    
    processes = []
    for i in range(num_instances):
        port = 5000 + i
        process = Process(target=run_instance, args=(port,))
        process.start()
        processes.append(process)
    
    print(f"\n✅ All {num_instances} instance(s) started successfully!")
    print("🔑 Supports ANY URL parameters automatically!")
    print("Press Ctrl+C to stop all instances\n")
    
    try:
        for process in processes:
            process.join()
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down all instances...")
        for process in processes:
            process.terminate()
            process.join()
        print("✅ All instances stopped successfully!")


if __name__ == '__main__':
    main()
