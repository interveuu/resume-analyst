import os
import sys

# Add root directory to python path so we can import backend.app & other root modules
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.app import app
