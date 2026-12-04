"""Run the synthetic knowledge retrieval benchmark; not clinical evidence."""

import json

from tests.test_knowledge_benchmark import evaluate

if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
