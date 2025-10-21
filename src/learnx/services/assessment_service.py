from typing import List, Dict, Any, Optional
from datetime import datetime
import structlog

from learnx.repositories.assessment_repository import AssessmentRepository
from learnx.repositories.lesson_repository import LessonRepository
from learnx.agents.assessment_agent import AssessmentAgent
from learnx.domain.models import AssessmentItem, AssessmentResult
from learnx.core.exceptions import ResourceNotFoundError

logger = structlog.get_logger(__name__)


class AssessmentService:
    """Service for assessment operations."""
    
    def __init__(
        self,
        assessment_repo: AssessmentRepository,
        lesson_repo: LessonRepository,
        assessment_agent: AssessmentAgent
    ):
        self.assessment_repo = assessment_repo
        self.lesson_repo = lesson_repo
        self.assessment_agent = assessment_agent
    
    async def generate_assessments(
        self,
        user_id: int,
        plan_node_id: int,
        lesson_content: Dict[str, Any],
        count: int = 5
    ) -> List[AssessmentItem]:
        """
        Generate assessment items for a lesson.
        
        Args:
            user_id: User ID
            plan_node_id: Plan node ID
            lesson_content: Lesson content
            count: Number of items to generate
        
        Returns:
            List of assessment items
        """
        logger.info(
            "generate_assessments",
            user_id=user_id,
            plan_node_id=plan_node_id,
            count=count
        )
        
        # Generate using assessment agent
        items_data = await self.assessment_agent.execute(
            lesson_content=lesson_content,
            difficulty="intermediate",
            count=count
        )
        
        # Create items in database
        db_items_data = []
        for item in items_data:
            db_items_data.append({
                "user_id": user_id,
                "plan_node_id": plan_node_id,
                "item_type": item["item_type"],
                "question": item["question"],
                "choices": item.get("choices"),
                "correct_answer": item.get("correct_answer"),
                "answer_index": item.get("answer_index")
            })
        
        db_items = self.assessment_repo.create_items(db_items_data)
        
        # Convert to response models
        assessment_items = []
        for db_item in db_items:
            assessment_items.append(AssessmentItem(
                id=db_item.id,
                item_type=db_item.item_type,
                question=db_item.question,
                choices=db_item.choices,
                hints_available=0
            ))
        
        logger.info("assessments_generated", count=len(assessment_items))
        return assessment_items
    
    async def submit_answer(
        self,
        user_id: int,
        item_id: int,
        answer: str,
        time_spent_seconds: Optional[int] = None
    ) -> tuple[AssessmentResult, Dict[str, Any]]:
        """
        Submit and score an assessment answer.
        
        Args:
            user_id: User ID
            item_id: Assessment item ID
            answer: User's answer
            time_spent_seconds: Time spent on question
        
        Returns:
            (assessment_result, progress_update)
        """
        logger.info("submit_answer", user_id=user_id, item_id=item_id)
        
        # Get item
        item = self.assessment_repo.get_by_id(item_id)
        if not item:
            raise ResourceNotFoundError("Item", item_id)
        
        # Check ownership
        if item.user_id != user_id:
            raise ResourceNotFoundError("Item", item_id)
        
        # Score the answer
        is_correct, score, feedback = self._score_answer(item, answer)
        
        # Calculate XP
        xp_earned = self._calculate_xp(score, time_spent_seconds, item.attempts)
        
        # Update item
        self.assessment_repo.submit_answer(
            item_id=item_id,
            user_answer=answer,
            is_correct=is_correct,
            score=score,
            feedback=feedback,
            time_spent=time_spent_seconds
        )
        
        # Update user progress
        progress = self.assessment_repo.get_user_progress(user_id, item.plan_node_id)
        if progress:
            new_mastery = self._calculate_mastery(progress.mastery_score, score)
            self.assessment_repo.update_user_progress(
                user_id=user_id,
                plan_node_id=item.plan_node_id,
                mastery_score=new_mastery,
                assessment_score=score
            )
        
        # Build result
        result = AssessmentResult(
            item_id=item_id,
            is_correct=is_correct,
            score=score,
            feedback=feedback,
            correct_answer=item.correct_answer if not is_correct else None,
            xp_earned=xp_earned
        )
        
        progress_data = {
            "xp_earned": xp_earned,
            "mastery_score": new_mastery if progress else 0.0
        }
        
        logger.info("answer_scored", item_id=item_id, score=score, xp=xp_earned)
        
        return result, progress_data
    
    def _score_answer(self, item, answer: str) -> tuple[bool, float, str]:
        """Score user's answer."""
        if item.item_type == "mcq":
            # MCQ scoring
            try:
                answer_idx = int(answer)
                is_correct = answer_idx == item.answer_index
                score = 1.0 if is_correct else 0.0
                feedback = "Correct!" if is_correct else "Incorrect. Try reviewing the lesson."
            except (ValueError, TypeError):
                is_correct = False
                score = 0.0
                feedback = "Invalid answer format."
        else:
            # Short answer - simplified scoring
            is_correct = answer.lower().strip() == item.correct_answer.lower().strip()
            score = 1.0 if is_correct else 0.0
            feedback = "Correct!" if is_correct else "Not quite. Check the lesson for hints."
        
        return is_correct, score, feedback
    
    def _calculate_xp(self, score: float, time_spent: Optional[int], attempts: int) -> int:
        """Calculate XP earned."""
        base_xp = int(score * 100)
        
        # Bonus for first attempt
        if attempts == 0:
            base_xp = int(base_xp * 1.5)
        
        # Time bonus (if completed quickly)
        if time_spent and time_spent < 60:
            base_xp += 10
        
        return max(base_xp, 0)
    
    def _calculate_mastery(self, current_mastery: float, new_score: float) -> float:
        """Calculate updated mastery score."""
        # Weighted average: 70% current, 30% new
        return min(1.0, current_mastery * 0.7 + new_score * 0.3)
