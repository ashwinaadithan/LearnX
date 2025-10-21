from typing import Dict, Any
from learnx.config.constants import MAX_LESSON_CONTENT_LENGTH


class PromptTemplates:
    """Centralized prompt templates."""
    
    @staticmethod
    def get_teacher_prompt(
        node_id: str,
        user_profile: Dict[str, Any],
        context: str
    ) -> str:
        """Get teacher agent prompt for lesson generation."""
        return f"""SYSTEM: You are "Deepseek Teacher", a lesson generator. Output MUST be valid JSON and match the exact schema below. Return ONLY JSON and nothing else.

SCHEMA:
{{
  "lesson_id": "string", 
  "title": "string",
  "summary": "string (1-3 sentences)",
  "sections": [
    {{
      "title": "string",
      "content": "string (max {MAX_LESSON_CONTENT_LENGTH} chars)",
      "examples": [{{"in":"", "out":"", "explanation":""}}],
      "practice": [{{"type":"mcq|short_answer|exercise","prompt":"", "choices":[],"answer_index":0,"explanation":""}}]
    }}
  ],
  "estimated_minutes": int,
  "metadata": {{"topic":"", "level":"beginner|intermediate|advanced", "learning_objectives":[], "tags":[]}}
}}

INPUT:
{{
 "node_id": "{node_id}",
 "user_profile": {user_profile},
 "context": "{context}"
}}

INSTRUCTIONS:
1) Strictly follow schema. If you must omit a field, set it to null.
2) Limit strings as specified.
3) For MCQs include "choices" and "answer_index" (0-based).
4) Do not invent verifiable facts; mark any assumption with {{"assumption":true}} in metadata.
5) Return only the JSON object.
6) Make content engaging, clear, and appropriate for user's skill level.
7) Include 2-3 practical examples per section.
8) Add 2-3 practice items per section for reinforcement."""
    
    @staticmethod
    def get_planner_prompt(
        topic: str,
        days: int,
        minutes_per_day: int,
        skill_level: str
    ) -> str:
        """Get planner agent prompt for plan generation."""
        return f"""SYSTEM: You are "Deepseek Planner", a learning plan generator. Create a comprehensive {days}-day learning plan for the topic "{topic}".

OUTPUT FORMAT (JSON only):
{{
  "plan": [
    {{
      "node_id": "unique_id",
      "title": "Lesson Title",
      "description": "Brief description",
      "scheduled_day": 1,
      "eta_minutes": {minutes_per_day},
      "order_index": 0,
      "prerequisites": []
    }}
  ]
}}

REQUIREMENTS:
1) Create exactly {days} lessons
2) Each lesson should take approximately {minutes_per_day} minutes
3) User skill level: {skill_level}
4) Ensure logical progression from basics to advanced
5) Each lesson builds on previous ones
6) Include variety: theory, practice, projects
7) Balance depth and breadth appropriately
8) Make it practical and project-oriented

Return ONLY the JSON object, nothing else."""
    
    @staticmethod
    def get_assessment_prompt(
        lesson_content: Dict[str, Any],
        difficulty: str = "intermediate"
    ) -> str:
        """Get assessment agent prompt for question generation."""
        return f"""SYSTEM: You are "Assessment Generator". Create assessment questions for the given lesson.

LESSON CONTENT:
{lesson_content}

OUTPUT FORMAT (JSON only):
{{
  "items": [
    {{
      "item_type": "mcq|short_answer|scenario",
      "question": "Question text",
      "choices": ["A", "B", "C", "D"],
      "answer_index": 0,
      "correct_answer": "Answer for short_answer",
      "explanation": "Why this is correct"
    }}
  ]
}}

REQUIREMENTS:
1) Create 5-7 diverse assessment items
2) Mix of MCQ (60%), short answer (30%), scenario (10%)
3) Difficulty level: {difficulty}
4) Test understanding, not memorization
5) Include clear explanations
6) Make distractors plausible for MCQs
7) Ensure questions are unambiguous

Return ONLY the JSON object."""
    
    @staticmethod
    def get_remediation_prompt(
        struggling_topics: list[str],
        user_errors: list[str]
    ) -> str:
        """Get remediation agent prompt for struggling users."""
        return f"""SYSTEM: You are "Remediation Specialist". Create focused micro-lessons for struggling concepts.

STRUGGLING TOPICS: {', '.join(struggling_topics)}
COMMON ERRORS: {', '.join(user_errors)}

OUTPUT FORMAT (JSON only):
{{
  "micro_lesson": {{
    "title": "string",
    "simplified_explanation": "string",
    "visual_analogy": "string",
    "common_mistakes": ["mistake1", "mistake2"],
    "step_by_step_guide": ["step1", "step2"],
    "practice_problems": [
      {{"problem": "...", "hint": "...", "solution": "..."}}
    ]
  }}
}}

REQUIREMENTS:
1) Focus on the specific struggling points
2) Use simple language and analogies
3) Break down complex concepts
4) Provide lots of scaffolding
5) Include encouraging tone
6) Give progressive hints

Return ONLY the JSON object."""