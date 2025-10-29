from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import os
from dotenv import load_dotenv
import sys
import os
import traceback

# Add current directory to path
sys.path.append(os.path.dirname(__file__))

load_dotenv()

app = Flask(__name__)
CORS(app)

@app.route('/chat', methods=['POST'])
def chat_with_agent():
    """Chat endpoint for flight agent"""
    try:
        data = request.get_json()
        if not data or 'message' not in data:
            return jsonify({'error': 'No message provided'}), 400
            
        user_message = data.get('message', '')
        
        print(f"📨 User: {user_message}")
        
        # Import here to avoid circular imports
        try:
            from agents.flight_agent import flight_agent
            response = flight_agent.chat(user_message)
        except Exception as e:
            print(f"❌ Agent error: {e}")
            traceback.print_exc()
            return jsonify({'error': f'Agent error: {str(e)}'}), 500
        
        print(f"🤖 Agent: {response}")
        return jsonify({'response': response})
        
    except Exception as e:
        print(f"❌ Server error: {e}")
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/')
def serve_frontend():
    return send_from_directory('frontend', 'index.html')

@app.route('/<path:path>')
def serve_static(path):
    return send_from_directory('frontend', path)

@app.route('/health')
def health_check():
    return jsonify({
        "status": "healthy", 
        "service": "Flight Booking Agent",
        "framework": "Flask"
    })

# Add favicon route to fix 404
@app.route('/favicon.ico')
def favicon():
    return send_from_directory('frontend', 'favicon.ico')

if __name__ == '__main__':
    print("🚀 Starting Flight Booking Agent on http://localhost:8000")
    print("📁 Make sure you have the following files:")
    print("   - agents/flight_agent.py")
    print("   - tools/real_flight_tools.py")
    print("   - frontend/index.html")
    app.run(host='0.0.0.0', port=8000, debug=True)