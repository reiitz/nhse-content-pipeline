"""
LLM-as-a-Judge evaluation system.
Week 5: Multi-criteria content evaluation
"""
import sqlite3
from datetime import datetime
from typing import List

from .anthropic_client import AnthropicClient
from .models import ContentEvaluation


class ContentJudge:
    """Evaluate content quality using LLM as judge."""

    CRITERIA = ['clarity', 'completeness', 'cohesiveness']

    EVAL_PROMPT = """You are evaluating NHS web content quality.

Criterion: {criterion}

Content:
{content}

Rate this content on {criterion} from 0-10, where:
- 0-3: Poor
- 4-6: Acceptable  
- 7-8: Good
- 9-10: Excellent

Respond in exactly this format:
Score: [number]
Feedback: [one sentence]
"""

    def __init__(self, db_path: str = 'pipeline.db'):
        self.db_path = db_path
        self.client = AnthropicClient()

    def evaluate_content(self, content_id: int) -> List[ContentEvaluation]:
        """Evaluate content on all criteria."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('SELECT markdown FROM processed_content WHERE id = ?', (content_id,))
        result = cursor.fetchone()
        conn.close()

        if not result:
            print(f"Content {content_id} not found")
            return []

        markdown = result[0]
        evaluations = []

        for criterion in self.CRITERIA:
            prompt = self.EVAL_PROMPT.format(
                criterion=criterion,
                content=markdown[:2000]
            )

            response = self.client.generate(prompt)
            score, feedback = self._parse_response(response)

            evaluation = ContentEvaluation(
                content_id=content_id,
                criterion=criterion,
                score=score,
                feedback=feedback,
                evaluated_at=datetime.now()
            )
            evaluation.save(self.db_path)
            evaluations.append(evaluation)

            print(f"  {criterion}: {score}/10 - {feedback}")

        return evaluations

    def _parse_response(self, response: str) -> tuple:
        """Parse score and feedback from LLM response."""
        try:
            lines = response.strip().split('\n')
            score_line = [l for l in lines if l.startswith('Score:')][0]
            feedback_line = [l for l in lines if l.startswith('Feedback:')][0]
            score = int(score_line.split(':')[1].strip())
            feedback = feedback_line.split(':', 1)[1].strip()
            return score, feedback
        except Exception:
            return 5, "Could not parse evaluation"


if __name__ == "__main__":
    judge = ContentJudge()
    print("Evaluating content 4...")
    judge.evaluate_content(4)