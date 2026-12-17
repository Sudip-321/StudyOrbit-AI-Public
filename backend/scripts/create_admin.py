"""
Administrator provisioning entrypoint for StudyOrbit AI.
Delegates to app.scripts.create_admin.
"""

import sys
import os

# Ensure backend root is on sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app.scripts.create_admin import provision_admin, main, is_valid_email

if __name__ == "__main__":
    main()
