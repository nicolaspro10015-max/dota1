# backend/utils.py
import logging, os
from datetime import datetime
LOG_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "dota_insight.log")
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
logging.basicConfig(filename=LOG_PATH, level=logging.INFO, format='%(asctime)s %(levelname)s: %(message)s')
def info(msg): logging.info(msg)
def warn(msg): logging.warning(msg)
def error(msg): logging.error(msg)