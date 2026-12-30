"""Config for managing intent for classification"""
from enum import Enum
class Intent(Enum):
    SCHEDULE = "schedule"
    FINANCE = "finance"
    NEWS = "news"
    SHOPPING = "shopping"
    HOME = "home"
    FOOD = "food"
    WRITING = "writing"
    IMAGE = "image"
    SECURITY = "security"
    GENERAL = "general"


INTENT_TO_MODEL = {
    Intent.SCHEDULE: "qwen2.5:7b",      # strict JSON extraction
    Intent.FINANCE:  "llama3.1:8b",     # reasoning, world knowledge
    Intent.NEWS:     "llama3.1:8b",     # summarization, current events
    Intent.SHOPPING: "llama3.1:8b",     # comparison, judgment
    Intent.HOME:     "qwen2.5:7b",      # structured device commands
    Intent.FOOD:     "llama3.1:8b",     # recommendations, local knowledge
    Intent.WRITING:  "qwen2.5:7b",      # already there, works
    Intent.IMAGE:    "gemma3:12b",      # unchanged — vision
    Intent.SECURITY: "qwen2.5:7b",      # structured log analysis
    Intent.GENERAL:  "llama3.1:8b",     # unchanged
}
ROUTER_MODEL = "qwen2.5:7b"
TEST_USER_ID = "00000000-0000-0000-0000-000000000001"