# Prerequisites:
# - Python 3.10.6
# - Ollama 0.24.0

# Create virtual environment
python -m venv venv

# Activate virtual environment

# Windows
venv\Scripts\activate

# Linux / macOS
source venv/bin/activate

# Download model
visit www.kaggle.com/datasets/seifachour12/gemma4-2b-ollama-compatible
Download it in same directory of the Modelfile

# Create Ollama model
ollama create gemma4-local -f Modelfile

# Install dependencies
pip install -r requirements.txt

# Run application
python app.py
