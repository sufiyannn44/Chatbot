from flask import Flask, render_template, request, jsonify, redirect, url_for, session
import os
from dotenv import load_dotenv
import google.generativeai as genai

# Load environment variables from .env (create a .env file in your project root)
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev_secret_key")  # For session management

# Configure Gemini API
# Recommended: put your API key in a .env file as GEMINI_API_KEY="your_key_here"
# If you really want to hardcode (not recommended), the default below will be used.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyA_amrdrP56UbDon31BB0DkDd9umEJdZR8")

if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
else:
    print("WARNING: GEMINI_API_KEY not found. Set it in your .env file as GEMINI_API_KEY=<your_key>")

# Print available models for debugging (safe to remove in production)
try:
    models = genai.list_models()
    for m in models:
        # Some model objects differ by SDK version; print repr to help debug
        try:
            if hasattr(m, "supported_generation_methods") and 'generateContent' in m.supported_generation_methods:
                print(f"Available model: {m.name}")
            else:
                # fallback print
                print(f"Model entry: {m}")
        except Exception:
            print(f"Model entry (raw): {m}")
except Exception as e:
    print(f"Error listing models: {e}")

@app.route('/')
def welcome():
    return render_template('welcome.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/login_process', methods=['POST'])
def login_process():
    # Placeholder login (no real auth)
    username = request.form.get('username', '')
    session['username'] = username
    return redirect(url_for('chat'))

@app.route('/chat')
def chat():
    # If username is not in session, redirect to login
    if 'username' not in session:
        return redirect(url_for('login'))
    
    username = session.get('username', 'User')
    return render_template('chat.html', username=username)

@app.route('/api/chat', methods=['POST'])
def process_chat():
    data = request.json or {}
    user_message = data.get('message', '').strip()
    
    if not user_message:
        return jsonify({"response": "Please enter a message"}), 400
    
    try:
        # Get available models and find the appropriate Gemini model
        models = []
        try:
            models = [m.name for m in genai.list_models()
                      if hasattr(m, "supported_generation_methods") and 'generateContent' in m.supported_generation_methods]
        except Exception:
            # If list_models returns simple strings or different shape, try a fallback
            try:
                models = [m for m in genai.list_models()]
            except Exception as inner_e:
                print(f"Could not list models: {inner_e}")
                models = []
        
        # Try to find a suitable model by common names
        model_name = None
        for model_option in ['gemini-1.5-pro', 'gemini-1.5-flash', 'gemini-pro', 'models/gemini-pro']:
            found = next((m for m in models if model_option in m), None)
            if found:
                model_name = found
                break
        
        if not model_name:
            # If no specific model found, use the first available text model
            if models:
                model_name = models[0]
            else:
                return jsonify({"response": "No suitable Gemini models found. Please check your API key and permissions."}), 500
        
        print(f"Using model: {model_name}")
        
        # Configure Gemini model (SDK shape may vary by version; this is a commonly used pattern)
        model = genai.GenerativeModel(model_name)
        
        # Generate response (SDKs differ; accept multiple response shapes)
        try:
            response = model.generate_content(user_message)
        except TypeError:
            # Some SDK versions expect a dict with prompt key
            response = model.generate_content({"prompt": user_message})
        
        # Extract text from response safely
        resp_text = None
        if hasattr(response, "text"):
            resp_text = response.text
        elif isinstance(response, dict) and response.get("content"):
            # fallback if response is dict-like
            resp_text = response.get("content")
        else:
            # last fallback: stringify
            resp_text = str(response)
        
        return jsonify({"response": resp_text})
    except Exception as e:
        print(f"Detailed error: {type(e).__name__}: {str(e)}")
        return jsonify({"response": f"Sorry, I encountered an error: {str(e)}"}), 500

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('welcome'))

if __name__ == '__main__':
    # In production, use a proper WSGI server and disable debug
    app.run(debug=True, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
