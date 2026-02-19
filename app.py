import os
import time
import json
from flask import Flask, render_template, jsonify, request
from remix_readiness import VersionControl, AudioDiffer, StemSeparator

app = Flask(__name__)

# Initialize components
vcs = VersionControl()
separator = StemSeparator()
differ = AudioDiffer()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/history', methods=['GET'])
def get_history():
    """Returns the commit history as a list of dictionaries."""
    history = []
    current_hash = vcs.get_head()
    
    while current_hash:
        commit_path = os.path.join(vcs.commits_dir, current_hash)
        if not os.path.exists(commit_path):
            break
            
        with open(commit_path, "r") as f:
            data = json.loads(f.read())
        
        data['hash'] = current_hash
        history.append(data)
        current_hash = data['parent']
        
    return jsonify(history)

@app.route('/api/commit/<commit_hash>', methods=['GET'])
def get_commit_details(commit_hash):
    """Returns details for a specific commit, including report content."""
    commit_path = os.path.join(vcs.commits_dir, commit_hash)
    if not os.path.exists(commit_path):
        return jsonify({'error': 'Commit not found'}), 404
        
    with open(commit_path, "r") as f:
        data = json.loads(f.read())
        
    report_content = ""
    if 'report_path' in data and os.path.exists(data['report_path']):
        with open(data['report_path'], "r") as f:
            report_content = f.read()
            
    data['report_content'] = report_content
    return jsonify(data)

@app.route('/api/files', methods=['GET'])
def get_files():
    """Lists available audio files in the current directory and subdirectories."""
    audio_extensions = {'.wav', '.mp3', '.aiff', '.flac', '.ogg'}
    files = []
    for root, dirs, files_in_dir in os.walk('.'):
        if 'venv' in root or '.git' in root or '.audiover' in root:
            continue
        for file in files_in_dir:
            if os.path.splitext(file)[1].lower() in audio_extensions:
                # Relative path from project root
                rel_path = os.path.relpath(os.path.join(root, file), '.')
                files.append(rel_path)
    return jsonify(files)

@app.route('/api/diff', methods=['POST'])
def run_diff():
    data = request.json
    old_file = data.get('old_file')
    new_file = data.get('new_file')
    version = data.get('version', f"web_{int(time.time())}")
    check_stems = data.get('deep_analysis', False)
    
    if not old_file or not new_file:
        return jsonify({'error': 'Missing old_file or new_file'}), 400
    
    # We need to capture the output of analyze_diff or modify it to return data.
    # Since analyze_diff prints to stdout, we can capture it,
    # OR we can trust the side effect (report generation) and read the report.
    # For now, let's run it and return success, client allows viewing logs via history.
    
    try:
        # Check if files exist
        if not os.path.exists(old_file) or not os.path.exists(new_file):
             return jsonify({'error': 'One or more input files not found'}), 404

        differ.analyze_diff(old_file, new_file, version, check_stems=check_stems)
        
        # Get the latest commit to return details
        head_hash = vcs.get_head()
        return jsonify({'status': 'success', 'commit': head_hash})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/separate', methods=['POST'])
def run_separate():
    data = request.json
    input_file = data.get('input_file')
    model = data.get('model', 'umxhq')
    
    if not input_file:
         return jsonify({'error': 'Missing input_file'}), 400
         
    if not os.path.exists(input_file):
        return jsonify({'error': 'Input file not found'}), 404

    try:
        output_path = separator.separate(input_file, model)
        if output_path:
            return jsonify({'status': 'success', 'output_path': output_path})
        else:
            return jsonify({'error': 'Separation failed (check server logs)'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/revert', methods=['POST'])
def run_revert():
    data = request.json
    commit_hash = data.get('commit')
    output_path = data.get('output_path', 'restored.wav')
    
    if not commit_hash:
        return jsonify({'error': 'Missing commit hash'}), 400

    try:
        vcs.revert(commit_hash, output_path)
        if os.path.exists(output_path):
             return jsonify({'status': 'success', 'output_path': output_path})
        else:
             return jsonify({'error': 'Revert failed to create file'}), 500
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)
